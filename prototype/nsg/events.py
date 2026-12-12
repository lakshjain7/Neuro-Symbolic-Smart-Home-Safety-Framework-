"""Step-event extraction from one PZEM channel.

An event is a change in the load on a plug: a device switching on or off, a phone
being connected, a print job starting. Detection uses two signals:

    P = active power (W)
    S = V * I (VA), which still moves when real power is tiny (reactive loads)

Reactive power is deliberately not used for detection: the module derives it from
current, and it reads 0 whenever the current field reads 0 (below ~0.02 A).

Event kinds
    step      : a persistent change in level
    spike     : up and straight back within one sample (candidate glitch or blip)
    gap_jump  : the level differs across a data gap (state changed while unobserved)
"""
from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

EVENT_COLUMNS = [
    "time", "node", "kind", "direction", "dP", "dS", "pf_est",
    "pre_P", "post_P", "n_samples", "gap_s",
]


def robust_sigma(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if x.size == 0:
        return 0.0
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


I_FLOOR_A = 0.02  # lowest current the PZEM reports (see ingest.I_FLOOR_A)


def _sign(dp: float, ds: float, thr_p: float) -> int:
    v = dp if abs(dp) > thr_p else ds
    return 1 if v > 0 else -1


def detect_events(
    df: pd.DataFrame,
    node: str,
    thr_p_w: float = 2.0,
    thr_s_va: float = 3.0,
    k: float = 5.0,
    max_gap_s: float = 60.0,
    rel: float = 0.2,
) -> pd.DataFrame:
    """Return an events table for one channel (``df`` from ``ingest.load_channel``)."""
    d = df.dropna(subset=["active_power", "voltage", "current"])
    if len(d) < 3:
        return _empty()
    t = d.index
    p = d["active_power"].to_numpy(float)
    s = (d["voltage"] * d["current"]).to_numpy(float)
    # Unit-safe: pandas >= 3 may store microseconds, so never assume nanoseconds.
    dt = np.asarray((t[1:] - t[:-1]).total_seconds(), dtype=float)
    dp = np.diff(p)
    ds = np.diff(s)
    inside = dt <= max_gap_s

    sig_p = robust_sigma(dp[inside])
    sig_s = robust_sigma(ds[inside])
    thr_p = max(k * sig_p, thr_p_w)
    thr_s = max(k * sig_s, thr_s_va)
    # The current field reads 0 below ~0.02 A, so V*I jumps by up to I_FLOOR*V (about
    # 4.8 VA) whenever a small load straddles that floor, with real power unchanged.
    # When either side of a step reads 0 A, require the S change to clear twice that.
    cur = d["current"].to_numpy(float)
    v = d["voltage"].to_numpy(float)
    floor_va = 2.0 * I_FLOOR_A * v[:-1]
    thr_s_vec = np.where((cur[:-1] == 0) | (cur[1:] == 0), np.maximum(thr_s, floor_va), thr_s)
    # A change must also be a meaningful fraction of the level it happens at, so the
    # natural wobble of a charging phone is not reported as a stream of steps.
    lvl_p = np.maximum(np.abs(p[:-1]), np.abs(p[1:]))
    lvl_s = np.maximum(np.abs(s[:-1]), np.abs(s[1:]))
    hit_p = (np.abs(dp) > thr_p) & (np.abs(dp) >= rel * lvl_p)
    hit_s = (np.abs(ds) > thr_s_vec) & (np.abs(ds) >= rel * lvl_s)
    hit = hit_p | hit_s

    rows: List[dict] = []
    groups = []  # (i0, i1, sign) over diffs inside continuous stretches
    i = 0
    n = len(dp)
    while i < n:
        if not hit[i]:
            i += 1
            continue
        if not inside[i]:
            rows.append(_row(t, p, s, node, "gap_jump", i, i, gap=dt[i]))
            i += 1
            continue
        sg = _sign(dp[i], ds[i], thr_p)
        j = i
        while j + 1 < n and hit[j + 1] and inside[j + 1] and _sign(dp[j + 1], ds[j + 1], thr_p) == sg:
            j += 1
        groups.append((i, j, sg))
        i = j + 1

    # A group directly followed by an opposite group that restores the level is a spike.
    merged = []
    g = 0
    while g < len(groups):
        a = groups[g]
        if g + 1 < len(groups):
            b = groups[g + 1]
            net_p = abs(p[b[1] + 1] - p[a[0]])
            net_s = abs(s[b[1] + 1] - s[a[0]])
            if b[0] == a[1] + 1 and b[2] == -a[2] and net_p < thr_p and net_s < thr_s:
                # A short pulse is a real load when P and S moved together at a plausible
                # power factor (a 60 s appliance run is only 2-3 samples at 20 s spacing).
                # A glitch moves one field, so dP/dS falls outside the physical range.
                if _coherent(dp[a[0]], ds[a[0]], thr_p) and _coherent(dp[b[1]], ds[b[1]], thr_p):
                    merged.append(("step", a[0], a[1]))
                    merged.append(("step", b[0], b[1]))
                else:
                    merged.append(("spike", a[0], b[1]))
                g += 2
                continue
        merged.append(("step", a[0], a[1]))
        g += 1

    for kind, i0, i1 in merged:
        rows.append(_row(t, p, s, node, kind, i0, i1))

    if not rows:
        return _empty()
    ev = pd.DataFrame(rows, columns=EVENT_COLUMNS)
    return ev.sort_values("time").reset_index(drop=True)


def _coherent(d_p: float, d_s: float, thr_p: float, pf_lo: float = 0.15, pf_hi: float = 1.05) -> bool:
    """True when a step in P is matched by a step in S with a physical power factor."""
    if abs(d_p) < thr_p or abs(d_s) < 1e-6 or np.sign(d_p) != np.sign(d_s):
        return False
    return pf_lo <= d_p / d_s <= pf_hi


def _row(t, p, s, node, kind, i0, i1, gap=np.nan) -> dict:
    pre, post = i0, i1 + 1
    if kind == "spike":
        # amplitude is measured to the peak sample, not to the restored level
        peak = i0 + 1
        d_p, d_s = p[peak] - p[pre], s[peak] - s[pre]
        post_p = p[peak]
    else:
        d_p, d_s = p[post] - p[pre], s[post] - s[pre]
        post_p = p[post]
    pf = float(np.clip(d_p / d_s, -1.0, 1.0)) if abs(d_s) > 1e-6 else np.nan
    return {
        "time": t[i0 + 1],
        "node": node,
        "kind": kind,
        "direction": "on" if (d_p > 0 or (abs(d_p) < 1e-9 and d_s > 0)) else "off",
        "dP": float(d_p),
        "dS": float(d_s),
        "pf_est": pf,
        "pre_P": float(p[pre]),
        "post_P": float(post_p),
        "n_samples": int(i1 - i0 + 1),
        "gap_s": float(gap) if kind == "gap_jump" else np.nan,
    }


def _empty() -> pd.DataFrame:
    """Typed empty result, so callers can use .dt and arithmetic unconditionally."""
    ev = pd.DataFrame({c: pd.Series(dtype=float) for c in EVENT_COLUMNS})
    ev["time"] = pd.Series(dtype="datetime64[ns]")
    ev["node"] = pd.Series(dtype=object)
    ev["kind"] = pd.Series(dtype=object)
    ev["direction"] = pd.Series(dtype=object)
    return ev


def concat_events(frames) -> pd.DataFrame:
    """Combine per-node event tables. Empty tables are dropped first, because an
    empty frame has no timezone and would turn the time column into plain objects."""
    parts = [f for f in frames if len(f)]
    if not parts:
        return _empty()
    return pd.concat(parts, ignore_index=True).sort_values("time").reset_index(drop=True)


# --------------------------------------------------------------------------- level shifts
def detect_level_shifts(
    df: pd.DataFrame,
    node: str,
    m: int = 3,
    k: float = 3.0,
    min_w: float = 2.0,
    rel: float = 0.15,
    max_gap_s: float = 60.0,
) -> pd.DataFrame:
    """Small persistent changes in power, found by comparing window means.

    For the boundary before sample i,  D_i = mean(P[i:i+m]) - mean(P[i-m:i]).
    Averaging m samples on each side shrinks the noise of the comparison by sqrt(m)
    compared with a single-sample difference, so a step that sits at about 2 sigma for
    the single difference can clear 3-4 sigma. A boundary is an event when |D_i| exceeds
    max(k * sigma_D, min_w) and is at least ``rel`` of the level, and only the strongest
    boundary of a run of neighbouring candidates is kept. Windows that cross a data gap
    longer than ``max_gap_s`` are skipped.
    """
    d = df.dropna(subset=["active_power"])
    n = len(d)
    if n < 2 * m + 2:
        return _empty()
    t = d.index
    p = d["active_power"].to_numpy(float)
    dt = np.asarray((t[1:] - t[:-1]).total_seconds(), dtype=float)
    D = np.full(n, np.nan)
    for i in range(m, n - m + 1):
        if dt[i - m:i + m - 1].max() > max_gap_s:
            continue
        D[i] = p[i:i + m].mean() - p[i - m:i].mean()
    ok = np.isfinite(D)
    if ok.sum() < 5:
        return _empty()
    sig = robust_sigma(D[ok])
    thr = max(k * sig, min_w)
    lvl = np.array([max(abs(p[max(i - m, 0):i].mean()) if i > 0 else 0.0,
                        abs(p[i:i + m].mean())) if ok[i] else 0.0 for i in range(n)])
    cand = ok & (np.abs(D) > thr) & (np.abs(D) >= rel * lvl)
    rows: List[dict] = []
    i = 0
    while i < n:
        if not cand[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and cand[j + 1] and np.sign(D[j + 1]) == np.sign(D[i]):
            j += 1
        b = i + int(np.argmax(np.abs(D[i:j + 1])))
        pre, post = p[b - m:b].mean(), p[b:b + m].mean()
        rows.append({"time": t[b], "node": node, "kind": "shift",
                     "direction": "on" if D[b] > 0 else "off", "dP": float(D[b]), "dS": np.nan,
                     "pf_est": np.nan, "pre_P": float(pre), "post_P": float(post),
                     "n_samples": int(m), "gap_s": np.nan})
        i = j + 1
    if not rows:
        return _empty()
    return pd.DataFrame(rows, columns=EVENT_COLUMNS)


def detect_all(df: pd.DataFrame, node: str, exclude_s: float = 60.0, **kw) -> pd.DataFrame:
    """Step events plus the small level shifts that no step event already explains."""
    steps = detect_events(df, node)
    shifts = detect_level_shifts(df, node, **kw)
    if len(shifts) and len(steps):
        st = steps[steps["kind"] == "step"]["time"]
        keep = [not ((st - r).abs() <= pd.Timedelta(seconds=exclude_s)).any() for r in shifts["time"]]
        shifts = shifts[keep]
    if len(shifts):
        shifts = shifts.assign(kind="step")
    return concat_events([steps, shifts])


# --------------------------------------------------------------------------- burst merging
def merge_bursts(ev: pd.DataFrame, max_off_s: float = 45.0, size_ratio: float = 2.0) -> pd.DataFrame:
    """Merge an appliance that runs in bursts into one run.

    An 'off' followed by an 'on' of similar size on the same node within ``max_off_s``
    is a pause inside one run, not two runs. Both events are dropped, so the burst
    sequence on-off-on-off becomes on ... off. ``max_off_s`` is two sampling intervals:
    a pause shorter than that can show up as at most one low sample.
    """
    if not len(ev):
        return ev
    out = ev.copy()
    drop = set()
    for node, g in out[out["kind"] == "step"].groupby("node"):
        g = g.sort_values("time")
        idx = list(g.index)
        for a, b in zip(idx[:-1], idx[1:]):
            if a in drop or b in drop:
                continue
            ea, eb = out.loc[a], out.loc[b]
            if ea["direction"] != "off" or eb["direction"] != "on":
                continue
            if (eb["time"] - ea["time"]).total_seconds() > max_off_s:
                continue
            r = abs(eb["dP"]) / max(abs(ea["dP"]), 1e-9)
            if 1.0 / size_ratio <= r <= size_ratio:
                drop.update((a, b))
    return out.drop(index=list(drop)).reset_index(drop=True)
