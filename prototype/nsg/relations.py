"""Learn temporal relations between plugs from step events.

Three relation types, each tested against a shuffled null so that a relation is
reported only if it beats what unrelated event streams would produce by chance:

sequence   "A <dir> is followed by B <dir> after about d seconds"
           statistic: number of A events with a B event inside (min_lag, window]
parallel   A and B are ON together more than independence predicts
exclusion  A and B are ON together less than independence predicts
           statistic (both): overlapping ON time

Null model: circular shift of the second stream inside the observation window.
It keeps each stream's own rhythm (event counts, spacing, durations) and destroys
only the alignment between the two. p-values are one-sided with the +1 correction;
families are corrected with Benjamini-Hochberg.

Limitation: a strictly periodic pair of streams has a periodic overlap profile, so a
shifted copy often looks just as good as the real alignment and p cannot get small.
Schedules (and real behaviour) need irregular timing for these tests to have power.

Only ``kind == 'step'`` events are used. Spikes and gap jumps are not behaviour.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

EDGE_COLUMNS = [
    "kind", "src", "dst", "n_src", "hits", "prob", "chance", "lift",
    "delay_s", "jitter_s", "overlap_ratio", "p", "q", "role",
]


# ---------------------------------------------------------------- helpers

def _seconds(ev: pd.DataFrame, t0: pd.Timestamp) -> np.ndarray:
    return np.asarray((ev["time"] - t0).dt.total_seconds(), dtype=float)


def _bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values (q-values)."""
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.clip(ranked, 0, 1)
    return q


def _first_following(src: np.ndarray, dst: np.ndarray, min_lag: float, window: float):
    """For each src time, lag to the first dst event at least min_lag later."""
    if len(dst) == 0:
        return np.zeros(len(src), bool), np.full(len(src), np.nan)
    idx = np.searchsorted(dst, src + min_lag, side="left")
    ok = idx < len(dst)
    lag = np.full(len(src), np.nan)
    lag[ok] = dst[idx[ok]] - src[ok]
    hit = np.zeros(len(src), bool)
    hit[ok] = lag[ok] <= window
    return hit, lag


def _shift_times(t: np.ndarray, shift: float, span: float) -> np.ndarray:
    return np.sort(np.mod(t + shift, span))


def _null_times(t: np.ndarray, rng, span: float, null: str, jitter_s: float) -> np.ndarray:
    """One draw of the null for the destination stream.

    ``shift``  rotate the whole stream by a random amount (keeps its internal rhythm).
    ``jitter`` move every event independently by U(-J, J) (keeps slow structure such as a
               fixed trial period, destroys only timing finer than J). Use it when the
               recording has a regular protocol rhythm: a rotation by a multiple of the
               period re-aligns the streams, so the shift null is too easy to match.
    """
    if null == "jitter":
        return np.sort(np.clip(t + rng.uniform(-jitter_s, jitter_s, size=len(t)), 0.0, span))
    return _shift_times(t, rng.uniform(0, span), span)


def state_intervals(ev: pd.DataFrame, node: str, t0: pd.Timestamp, t1: pd.Timestamp) -> List[Tuple[float, float]]:
    """ON intervals (seconds from t0) of a node, from its on/off step events.

    A node that starts with an 'off' event is assumed to have been ON from t0.
    A final unmatched 'on' stays ON until t1.
    """
    e = ev[(ev["node"] == node) & (ev["kind"] == "step")].sort_values("time")
    span = (t1 - t0).total_seconds()
    out, start = [], None
    for _, r in e.iterrows():
        t = (r["time"] - t0).total_seconds()
        if r["direction"] == "on":
            if start is None:
                start = t
        else:
            if start is None:
                start = 0.0
            out.append((start, t))
            start = None
    if start is not None:
        out.append((start, span))
    return [(a, b) for a, b in out if b > a]


def _rotate_intervals(iv: List[Tuple[float, float]], shift: float, span: float) -> List[Tuple[float, float]]:
    out = []
    for a, b in iv:
        a2, b2 = a + shift, b + shift
        a2m = a2 % span
        b2m = a2m + (b2 - a2)
        if b2m <= span:
            out.append((a2m, b2m))
        else:
            out.append((a2m, span))
            out.append((0.0, b2m - span))
    return out


def _overlap(a: List[Tuple[float, float]], b: List[Tuple[float, float]]) -> float:
    a = sorted(a)
    b = sorted(b)
    i = j = 0
    tot = 0.0
    while i < len(a) and j < len(b):
        lo = max(a[i][0], b[j][0])
        hi = min(a[i][1], b[j][1])
        if hi > lo:
            tot += hi - lo
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return tot


# ---------------------------------------------------------------- learners

def _edges_for(window_s: float, min_lag_s: float) -> List[float]:
    base = [min_lag_s, 45, 75, 105, 135, 180, 240, 300, 420, 600]
    e = sorted({x for x in base if min_lag_s <= x < window_s} | {min_lag_s, float(window_s)})
    return e


def _band_matrix(src: np.ndarray, dst: np.ndarray, edges: List[float]):
    """Hit indicator for every delay band [edges[i], edges[j]) with i < j.

    Returns (bands, hit) with hit of shape (n_bands, n_src); hit[b, k] is True when
    at least one dst event falls in band b after src event k.
    """
    idx = np.stack([np.searchsorted(dst, src + e, side="left") for e in edges])
    bands = [(i, j) for i in range(len(edges)) for j in range(i + 1, len(edges))]
    hit = np.stack([idx[j] > idx[i] for i, j in bands])
    return bands, hit, idx


def _refine_probability(src, dst, delay, jitter, min_lag_s, span, rng, n_shuffle=200, null="shift", jitter_s=150.0):
    """Probability that B follows A in the learned delay band, corrected for chance.

    The detection band is chosen to maximise significance, so it can be narrower than
    the true delay spread. Here the band is delay +/- 3 jitter. With c the hit rate
    expected from shuffled streams and r the observed rate, the relation probability
    is (r - c) / (1 - c), clipped to [0, 1].
    """
    if not np.isfinite(delay) or len(src) == 0 or len(dst) == 0:
        return np.nan, np.nan, np.nan
    half = 3.0 * max(jitter if np.isfinite(jitter) else 0.0, 10.0)
    lo, hi = max(min_lag_s, delay - half), delay + half
    def rate(d):
        return float(np.mean(np.searchsorted(d, src + hi, "left") > np.searchsorted(d, src + lo, "left")))
    r = rate(dst)
    c = float(np.mean([rate(_null_times(dst, rng, span, null, jitter_s)) for _ in range(n_shuffle)]))
    prob = float(np.clip((r - c) / (1 - c), 0, 1)) if c < 1 else np.nan
    return prob, c, (r / c if c > 0 else np.inf)


def learn_sequences(
    ev: pd.DataFrame,
    t0: pd.Timestamp,
    t1: pd.Timestamp,
    window_s: float = 300.0,
    min_lag_s: float = 15.0,
    min_src: int = 6,
    n_perm: int = 500,
    seed: int = 0,
    null: str = "shift",
    jitter_s: float = 150.0,
) -> pd.DataFrame:
    """Lagged 'A then B' edges between different nodes.

    For each ordered pair the delay is not assumed: every delay band between
    ``min_lag_s`` and ``window_s`` is scored by how far its hit count sits above the
    shuffled null (a z-score from the same shuffles). The best band is the test
    statistic, and the same best-band selection is repeated inside every shuffle,
    so choosing the band after seeing the data does not inflate significance.
    """
    rng = np.random.default_rng(seed)
    span = (t1 - t0).total_seconds()
    st = ev[ev["kind"] == "step"]
    types = sorted({(n, d) for n, d in zip(st["node"], st["direction"])})
    times = {ty: np.sort(_seconds(st[(st["node"] == ty[0]) & (st["direction"] == ty[1])], t0)) for ty in types}
    edges = _edges_for(window_s, min_lag_s)
    rows = []
    for a in types:
        for b in types:
            if a[0] == b[0] or len(times[a]) < min_src:
                continue
            src, dst = times[a], times[b]
            bands, hit, idx = _band_matrix(src, dst, edges)
            obs_counts = hit.sum(axis=1).astype(float)
            null_counts = np.empty((n_perm, len(bands)))
            for k in range(n_perm):
                _, h, _ = _band_matrix(src, _null_times(dst, rng, span, null, jitter_s), edges)
                null_counts[k] = h.sum(axis=1)
            mu = null_counts.mean(axis=0)
            sd = null_counts.std(axis=0)
            sd = np.where(sd < 1e-9, 1e-9, sd)
            z_obs = (obs_counts - mu) / sd
            z_null = (null_counts - mu) / sd
            best = int(np.argmax(z_obs))
            p = (1 + np.sum(z_null.max(axis=1) >= z_obs[best])) / (1 + n_perm)
            i, j = bands[best]
            n_src = len(src)
            hits = int(obs_counts[best])
            # delay of the first dst event inside the best band, for hit src events
            first = np.where(hit[best], dst[np.minimum(idx[i], len(dst) - 1)] - src, np.nan)
            lags = first[np.isfinite(first)] if len(dst) else np.array([])
            delay = float(np.median(lags)) if len(lags) else np.nan
            jit = float(1.4826 * np.median(np.abs(lags - np.median(lags)))) if len(lags) else np.nan
            prob, chance, lift = _refine_probability(src, dst, delay, jit, min_lag_s, span, rng, null=null, jitter_s=jitter_s)
            rows.append({
                "kind": "sequence", "src": f"{a[0]}:{a[1]}", "dst": f"{b[0]}:{b[1]}",
                "n_src": n_src, "hits": hits, "prob": prob, "chance": chance,
                "lift": lift, "delay_s": delay, "jitter_s": jit,
                "overlap_ratio": np.nan, "p": p, "q": np.nan,
            })
    out = pd.DataFrame(rows, columns=EDGE_COLUMNS)
    if len(out):
        out["q"] = _bh(out["p"].to_numpy())
    return out


def learn_overlaps(
    ev: pd.DataFrame,
    t0: pd.Timestamp,
    t1: pd.Timestamp,
    n_perm: int = 500,
    seed: int = 0,
    min_on_s: float = 60.0,
) -> pd.DataFrame:
    """Parallel (together more than chance) and exclusion (together less than chance)."""
    rng = np.random.default_rng(seed)
    span = (t1 - t0).total_seconds()
    nodes = sorted(ev["node"].unique())
    iv = {n: state_intervals(ev, n, t0, t1) for n in nodes}
    rows = []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            if sum(y - x for x, y in iv[a]) < min_on_s or sum(y - x for x, y in iv[b]) < min_on_s:
                continue
            obs = _overlap(iv[a], iv[b])
            null = np.array([_overlap(iv[a], _rotate_intervals(iv[b], rng.uniform(0, span), span))
                             for _ in range(n_perm)])
            mean_null = float(null.mean())
            ratio = obs / mean_null if mean_null > 0 else np.inf
            p_par = (1 + np.sum(null >= obs)) / (1 + n_perm)
            p_exc = (1 + np.sum(null <= obs)) / (1 + n_perm)
            kind, p = ("parallel", p_par) if p_par <= p_exc else ("exclusion", p_exc)
            rows.append({
                "kind": kind, "src": a, "dst": b, "n_src": len(iv[a]), "hits": len(iv[b]),
                "prob": np.nan, "chance": np.nan, "lift": np.nan, "delay_s": np.nan,
                "jitter_s": np.nan, "overlap_ratio": ratio, "p": p, "q": np.nan,
            })
    out = pd.DataFrame(rows, columns=EDGE_COLUMNS)
    if len(out):
        out["q"] = _bh(out["p"].to_numpy())
    return out


def learn_relations(
    ev: pd.DataFrame,
    t0: pd.Timestamp,
    t1: pd.Timestamp,
    alpha: float = 0.05,
    min_lift: float = 1.5,
    **kw,
) -> pd.DataFrame:
    """All relation types; returns only edges that pass the q-value and effect-size bars."""
    seq = learn_sequences(ev, t0, t1, **{k: v for k, v in kw.items() if k in
                                          ("window_s", "min_lag_s", "min_src", "n_perm", "seed", "null", "jitter_s")})
    ovl = learn_overlaps(ev, t0, t1, **{k: v for k, v in kw.items() if k in ("n_perm", "seed", "min_on_s")})
    keep_seq = seq[(seq["q"] < alpha) & (seq["lift"] >= min_lift) & (seq["hits"] >= 4)] if len(seq) else seq
    if len(ovl):
        par = (ovl["kind"] == "parallel") & (ovl["overlap_ratio"] >= min_lift)
        exc = (ovl["kind"] == "exclusion") & (ovl["overlap_ratio"] <= 1 / min_lift)
        keep_ovl = ovl[(ovl["q"] < alpha) & (par | exc)]
    else:
        keep_ovl = ovl
    out = pd.concat([keep_seq, keep_ovl], ignore_index=True)
    if not len(out):
        return out
    # Role: relations are about what STARTS. A sequence ending in an 'on' event is a trigger.
    # One ending in an 'off' event is usually an echo: if B starts after A, B's end also lines
    # up with A's events through the shared durations, without being a second relation.
    out["role"] = np.where(out["kind"] != "sequence", "relation",
                           np.where(out["dst"].str.endswith(":on"), "trigger", "echo"))
    return out.sort_values("q").reset_index(drop=True)


def adjacency(edges: pd.DataFrame, nodes: List[str]) -> np.ndarray:
    """Node-level weighted adjacency for a graph model (echo edges are skipped).

    A[i, j] for a sequence edge i -> j is the excess probability (prob - chance).
    Parallel edges add a symmetric positive weight; exclusion edges a symmetric
    negative one (weight = log overlap ratio, clipped to +-2).
    """
    ix = {n: i for i, n in enumerate(nodes)}
    A = np.zeros((len(nodes), len(nodes)))
    if "role" in edges.columns:
        edges = edges[edges["role"] != "echo"]       # echoes are not separate relations
    for _, r in edges.iterrows():
        if r["kind"] == "sequence":
            s, d = r["src"].split(":")[0], r["dst"].split(":")[0]
            A[ix[s], ix[d]] = max(A[ix[s], ix[d]], r["prob"] - r["chance"])
        else:
            w = float(np.clip(np.log(r["overlap_ratio"]), -2, 2)) if np.isfinite(r["overlap_ratio"]) else 2.0
            A[ix[r["src"]], ix[r["dst"]]] = A[ix[r["dst"]], ix[r["src"]]] = w
    return A
