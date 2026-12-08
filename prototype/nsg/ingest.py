"""Ingestion, quality flags and three-channel alignment for PZEM-004T data.

Raw data is never modified. Every step returns new frames and attaches
flags/masks, so a downstream stage can always see why a value was dropped.

Columns expected per channel (ThingSpeak field names used by the MCP reader):
    time, voltage, current, active_power, apparent_power, reactive_power,
    power_factor, frequency, energy
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

FIELDS = [
    "voltage", "current", "active_power", "apparent_power",
    "reactive_power", "power_factor", "frequency", "energy",
]

# Hard physical limits for a PZEM-004T (10 A module) on a 230 V / 50 Hz supply.
LIMITS = {
    "voltage": (80.0, 280.0),
    "current": (0.0, 10.0),
    "active_power": (0.0, 2300.0),
    "power_factor": (0.0, 1.0),
    "frequency": (45.0, 65.0),
}

# Meter offset seen at zero current (0.4-0.9 W was observed on idle plugs).
P_OFFSET_W = 1.0
# Lowest current the module reports; below it the current field reads 0 while the
# power register can still show a few watts (seen on 2026-12-08: 2.4-3.0 W at 0 A).
I_FLOOR_A = 0.02
# Consecutive identical (V, I, P) readings before a stuck-value flag is raised.
REPEAT_RUN = 4


def load_channel(df: pd.DataFrame, node: str, tz: Optional[str] = "Asia/Kolkata") -> pd.DataFrame:
    """Normalise one channel's rows into a time-indexed frame (raw values kept)."""
    out = df.copy()
    out["time"] = pd.to_datetime(out["time"], utc=False)
    if out["time"].dt.tz is None and tz:
        out["time"] = out["time"].dt.tz_localize(tz)
    out = out.sort_values("time").drop_duplicates("time", keep="first")
    out = out.set_index("time")
    for f in FIELDS:
        if f not in out.columns:
            out[f] = np.nan
    out["node"] = node
    return out[FIELDS + ["node"]]


def quality_flags(df: pd.DataFrame, rated_w: float = 2300.0) -> pd.DataFrame:
    """Boolean flag columns for suspect values. A flag is evidence, not a verdict."""
    fl = pd.DataFrame(index=df.index)
    for f, (lo, hi) in LIMITS.items():
        fl[f"range_{f}"] = (df[f] < lo) | (df[f] > hi)
    fl["range_active_power"] |= df["active_power"] > rated_w
    # Real power with no current. The meter reports 0 A below roughly 0.02 A, so a
    # genuine small load still shows power up to I_FLOOR_A * V (about 4.8 W at 240 V),
    # plus the idle offset. Only power above that bound is inconsistent with I == 0.
    bound = I_FLOOR_A * df["voltage"].fillna(230.0) + P_OFFSET_W
    fl["power_without_current"] = (df["current"] == 0) & (df["active_power"] > bound)
    # Energy counter must not run backwards.
    fl["energy_regress"] = df["energy"].diff() < 0
    # Stuck value: the same V, I, P vector repeated for a run. One exact repeat is
    # normal for a steady load at 0.1 V / 0.001 A / 0.1 W resolution (seen on a real
    # speaker), so only runs of REPEAT_RUN identical readings are flagged. Idle
    # all-zero rows are excluded: they repeat legitimately.
    cols = ["voltage", "current", "active_power"]
    dif = df[cols].diff()
    # The first row has no predecessor (diff is NaN), so it can never be a repeat.
    same = dif.notna().all(axis=1) & (dif.abs().sum(axis=1) == 0) & (df["current"] > 0)
    run = same.groupby((~same).cumsum()).cumsum()
    fl["repeat"] = run >= REPEAT_RUN
    return fl


@dataclass
class Gap:
    start: pd.Timestamp
    end: pd.Timestamp
    nodes: tuple

    @property
    def seconds(self) -> float:
        return (self.end - self.start).total_seconds()

    @property
    def common(self) -> bool:
        """True if every observed node is silent at once (not a single-meter fault)."""
        return len(self.nodes) > 1


def find_gaps(frames: Dict[str, pd.DataFrame], min_gap_s: float = 60.0) -> List[Gap]:
    """Per-node gaps, merged into a single Gap when all nodes are silent together."""
    per_node = {}
    for node, df in frames.items():
        t = df.index.to_series()
        d = t.diff().dt.total_seconds()
        idx = d[d > min_gap_s].index
        per_node[node] = [(t.shift(1)[i], i) for i in idx]
    gaps: List[Gap] = []
    names = list(frames)
    used = set()
    for a_name in names:
        for (s, e) in per_node[a_name]:
            if (a_name, s, e) in used:
                continue
            members = [a_name]
            used.add((a_name, s, e))
            for b_name in names:
                if b_name == a_name:
                    continue
                for (s2, e2) in per_node[b_name]:
                    if (b_name, s2, e2) in used:
                        continue
                    # Overlapping silent intervals count as the same outage.
                    if s2 < e and s < e2:
                        members.append(b_name)
                        used.add((b_name, s2, e2))
                        break
            gaps.append(Gap(s, e, tuple(sorted(members))))
    gaps.sort(key=lambda g: g.start)
    return gaps


def align(
    frames: Dict[str, pd.DataFrame],
    step_s: int = 20,
    tol_s: float = 10.0,
    fields: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Place the channels on one common time grid.

    Each grid slot takes the nearest sample from each node within +/- tol_s.
    Nothing is forward-filled: a missing slot stays NaN and ``<node>__age_s`` holds
    the distance to the sample that was used (NaN if none). The meters sample
    asynchronously (a few seconds apart), which is why short events can look
    shifted between nodes; the age columns keep that visible.
    """
    fields = fields or ["voltage", "current", "active_power", "reactive_power", "power_factor", "energy"]
    start = min(df.index.min() for df in frames.values()).floor(f"{step_s}s")
    # floor, not ceil: a slot past the last real sample would be a phantom gap.
    end = max(df.index.max() for df in frames.values()).floor(f"{step_s}s")
    grid = pd.date_range(start, end, freq=f"{step_s}s")
    cols = {}
    for node, df in frames.items():
        src = df[fields].copy()
        src["_t"] = src.index
        tgt = pd.DataFrame({"grid": grid})
        merged = pd.merge_asof(
            tgt, src.reset_index(drop=True).sort_values("_t"),
            left_on="grid", right_on="_t", direction="nearest",
            tolerance=pd.Timedelta(seconds=tol_s),
        )
        age = (merged["_t"] - merged["grid"]).abs().dt.total_seconds()
        for f in fields:
            cols[(node, f)] = merged[f].to_numpy()
        cols[(node, "age_s")] = age.to_numpy()
    out = pd.DataFrame(cols, index=grid)
    out.columns = pd.MultiIndex.from_tuples(out.columns, names=["node", "field"])
    return out


def missing_mask(aligned: pd.DataFrame) -> pd.DataFrame:
    """True where a node has no sample in a slot."""
    nodes = aligned.columns.get_level_values("node").unique()
    return pd.DataFrame({n: aligned[(n, "age_s")].isna() for n in nodes}, index=aligned.index)
