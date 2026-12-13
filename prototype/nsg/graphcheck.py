"""Use learned relations to catch a *broken* relation: A fires, its usual follower B does not.

A sequence edge A -> B with hit probability p says: after A, B follows within the window with
probability p. One miss has probability (1-p) and is weak evidence; k misses in a row on the same
edge have probability (1-p)^k, i.e. a surprise of -k ln(1-p) nats. An alarm needs k_min misses in a row.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def _times(ev: pd.DataFrame, key: str) -> np.ndarray:
    node, d = key.split(":")
    e = ev[(ev["node"] == node) & (ev["kind"] == "step") & (ev["direction"] == d)]
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    return np.sort((pd.to_datetime(e["time"], utc=True) - epoch).dt.total_seconds().to_numpy())


def missing_follower_alarms(ev: pd.DataFrame, edges: List[Tuple[str, str, float]], window_s: float = 300.0,
                            min_lag_s: float = 5.0, k_min: int = 2) -> pd.DataFrame:
    """edges: (src_key, dst_key, hit_probability). Returns one row per alarm: edge, time of the k-th miss."""
    rows = []
    for src, dst, p in edges:
        a, b = _times(ev, src), _times(ev, dst)
        miss = np.array([not ((b > t + min_lag_s) & (b <= t + window_s)).any() for t in a])
        run = 0
        for t, m in zip(a, miss):
            run = run + 1 if m else 0
            if run == k_min:
                rows.append({"src": src, "dst": dst, "time": pd.Timestamp(t, unit="s", tz="UTC"),
                             "surprise": -k_min * np.log(max(1 - min(p, 0.999), 1e-3))})
    return pd.DataFrame(rows, columns=["src", "dst", "time", "surprise"])


def all_pairs(ev: pd.DataFrame, t0, t1, window_s: float = 300.0, min_lag_s: float = 5.0) -> List[Tuple[str, str, float]]:
    """Fully connected graph: every ordered pair of (node:direction) keys with its raw hit rate."""
    keys = sorted({f"{n}:{d}" for n, d in zip(ev[ev.kind == "step"].node, ev[ev.kind == "step"].direction)})
    out = []
    for s in keys:
        a = _times(ev, s)
        for d in keys:
            if s == d or len(a) == 0:
                continue
            b = _times(ev, d)
            hit = np.mean([((b > t + min_lag_s) & (b <= t + window_s)).any() for t in a])
            out.append((s, d, float(hit)))
    return out
