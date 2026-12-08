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
) -> pd.DataFrame:
    """Return an events table for one channel (``df`` from ``ingest.load_channel``)."""
    d = df.dropna(subset=["active_power", "voltage", "current"])
    if len(d) < 3:
        return pd.DataFrame(columns=EVENT_COLUMNS)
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
    hit = (np.abs(dp) > thr_p) | (np.abs(ds) > thr_s)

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
                merged.append(("spike", a[0], b[1]))
                g += 2
                continue
        merged.append(("step", a[0], a[1]))
        g += 1

    for kind, i0, i1 in merged:
        rows.append(_row(t, p, s, node, kind, i0, i1))

    if not rows:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    ev = pd.DataFrame(rows, columns=EVENT_COLUMNS)
    return ev.sort_values("time").reset_index(drop=True)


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
