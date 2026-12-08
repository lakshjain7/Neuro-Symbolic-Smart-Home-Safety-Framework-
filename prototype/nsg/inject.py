"""Software fault injection on a copy of recorded data, with exact labels.

The clean recording is never touched. ``inject`` returns a corrupted copy plus a
label table, so detectors are scored on faults whose position and type are known.
Injected faults are marked ``source='injected'`` and must be reported separately
from real events.

Fault types
    spike         one or two samples jump far from the true value
    stuck         the reading freezes at its last value
    drift         a slowly growing bias is added to the reading
    field_corrupt a single field is scaled to a wrong value (e.g. current x5)
    noise         the reading becomes much noisier
    zero          the field reads 0 (dead input) while the others look normal
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

LABEL_COLUMNS = ["start", "end", "node", "field", "fault", "magnitude", "source"]
FAULTS = ["spike", "stuck", "drift", "field_corrupt", "noise", "zero"]


@dataclass
class Fault:
    node: str
    field: str
    fault: str
    start: int          # slot index into the aligned grid
    length: int         # number of slots
    magnitude: float = 1.0


def _scale(field: str, series: pd.Series) -> float:
    """A reference size for the field so magnitudes are comparable across fields."""
    ref = series.dropna()
    base = {"voltage": 230.0, "current": 0.5, "active_power": 50.0}.get(field, 1.0)
    return max(float(ref.abs().median()) if len(ref) else base, base * 0.05)


def apply_fault(aligned: pd.DataFrame, f: Fault, rng: np.random.Generator) -> pd.DataFrame:
    col = (f.node, f.field)
    s = aligned[col].copy()
    a, b = f.start, min(f.start + f.length, len(s))
    seg = s.iloc[a:b].to_numpy(dtype=float)
    ref = _scale(f.field, s)
    if f.fault == "spike":
        seg = seg + f.magnitude * ref * rng.choice([-1.0, 1.0]) * 3.0 + 0.0 * seg
        seg = np.where(seg < 0, np.abs(seg), seg)
    elif f.fault == "stuck":
        seg = np.full_like(seg, s.iloc[max(a - 1, 0)])
    elif f.fault == "drift":
        seg = seg + f.magnitude * ref * 0.5 * np.linspace(0, 1, len(seg))
    elif f.fault == "field_corrupt":
        seg = seg * (1.0 + 4.0 * f.magnitude)
    elif f.fault == "noise":
        seg = seg + rng.normal(0, f.magnitude * ref * 0.25, len(seg))
        seg = np.clip(seg, 0, None)
    elif f.fault == "zero":
        seg = np.zeros_like(seg)
    else:
        raise ValueError(f"unknown fault {f.fault!r}")
    out = aligned.copy()
    out.iloc[a:b, out.columns.get_loc(col)] = seg
    return out


def plan_faults(
    aligned: pd.DataFrame,
    n: int,
    seed: int = 0,
    faults: Optional[List[str]] = None,
    fields: Optional[List[str]] = None,
    min_gap_slots: int = 12,
) -> List[Fault]:
    """Place n non-overlapping, *effective* faults.

    A multiplicative fault (zero, field_corrupt) on an idle reading changes nothing, so
    those are only placed where the target field is clearly non-zero. 'stuck' is only
    injected on voltage: freezing the power or current of a steady load cannot be told
    from the load simply being steady (a single-channel identifiability limit), so it
    is not a fair test of a detector."""
    rng = np.random.default_rng(seed)
    faults = faults or FAULTS
    fields = fields or ["voltage", "current", "active_power"]
    nodes = list(aligned.columns.get_level_values("node").unique())
    length = {"spike": (1, 2), "stuck": (6, 14), "drift": (12, 30), "field_corrupt": (3, 8),
              "noise": (8, 20), "zero": (3, 8)}
    plan: List[Fault] = []
    taken = np.zeros(len(aligned), bool)
    tries = 0
    while len(plan) < n and tries < n * 200:
        tries += 1
        ft = str(rng.choice(faults))
        lo, hi = length[ft]
        ln = int(rng.integers(lo, hi + 1))
        st = int(rng.integers(8, max(9, len(aligned) - ln - 8)))
        lo_i, hi_i = max(0, st - min_gap_slots), min(len(aligned), st + ln + min_gap_slots)
        if taken[lo_i:hi_i].any():
            continue
        node = str(rng.choice(nodes))
        field = "voltage" if ft == "stuck" else str(rng.choice(fields))
        if ft in ("zero", "field_corrupt"):
            floor = {"voltage": 100.0, "current": 0.03, "active_power": 3.0}[field]
            seg = aligned[(node, field)].iloc[st:st + ln]
            if not (seg > floor).all():
                continue
        taken[st:st + ln] = True
        plan.append(Fault(node, field, ft, st, ln, float(rng.uniform(0.7, 1.5))))
    return sorted(plan, key=lambda x: x.start)


def inject(aligned: pd.DataFrame, plan: List[Fault], seed: int = 0):
    """Apply a plan to a copy. Returns (corrupted, labels)."""
    rng = np.random.default_rng(seed)
    out = aligned.copy()
    rows = []
    idx = aligned.index
    for f in plan:
        out = apply_fault(out, f, rng)
        rows.append({
            "start": idx[f.start],
            "end": idx[min(f.start + f.length, len(idx)) - 1],
            "node": f.node, "field": f.field, "fault": f.fault,
            "magnitude": f.magnitude, "source": "injected",
        })
    return out, pd.DataFrame(rows, columns=LABEL_COLUMNS)
