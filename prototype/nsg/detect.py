"""Detector bank: is this reading a sensor fault, a bad sample, or a real event?

Every detector is a rule or a robust statistic that needs no training. It looks at
the aligned three-channel grid (columns = (node, field)) and returns detections:

    start, end, node, field, detector, cause

``cause`` is a first attribution, one of
    instrument_fault   a meter's own reading is wrong or frozen
    data_path          the sample is corrupted in transit (out of range)
    undetermined       a change that one channel alone cannot classify

A real process change (a device switching) never appears here: those are steps for
``events.py``. A detection means "do not trust this value", and the attribution may
honestly be ``undetermined``.
"""
from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

from . import ingest

DET_COLUMNS = ["start", "end", "node", "field", "detector", "cause"]

# Floors for the robust spike test, from the noise floors seen on real idle plugs.
HAMPEL_FLOOR = {"voltage": 1.5, "current": 0.06, "active_power": 3.0}
STUCK_V_RUN = 6    # V moves in 0.1 V steps with the mains; 6 identical readings in a row is not noise
COHERENCE_ABS_W = 1.5
COHERENCE_REL = 0.35
VOTE_TOL_V = 2.0   # meters on one supply agreed within ~0.5 V; 2 V is four times that
IDENT_TOL = 0.05   # P may exceed V*I by this fraction before it is called inconsistent
IDENT_FLOOR_W = 1.0


def _runs(mask: np.ndarray, max_hole: int = 1):
    """Contiguous True runs, merging holes of up to max_hole slots."""
    idx = np.flatnonzero(mask)
    if len(idx) == 0:
        return []
    runs, s, p = [], idx[0], idx[0]
    for i in idx[1:]:
        if i - p > max_hole + 1:
            runs.append((s, p))
            s = i
        p = i
    runs.append((s, p))
    return runs


def _emit(aligned, node, field, detector, cause, mask) -> List[dict]:
    idx = aligned.index
    return [{"start": idx[a], "end": idx[b], "node": node, "field": field,
             "detector": detector, "cause": cause} for a, b in _runs(np.asarray(mask, bool))]


def hampel(x: pd.Series, win: int = 7, k: float = 5.0, floor: float = 0.0) -> np.ndarray:
    med = x.rolling(win, center=True, min_periods=3).median()
    mad = (x - med).abs().rolling(win, center=True, min_periods=3).median() * 1.4826
    dev = (x - med).abs()
    return ((dev > np.maximum(k * mad.fillna(0), floor)) & x.notna()).to_numpy()


def _coherent_change(v: pd.Series, i: pd.Series, p: pd.Series, win: int) -> np.ndarray:
    """True where P and S=V*I moved together at the local power factor.

    A real load fluctuation (a charging phone, a motor) changes current and power in
    proportion: dP ~ pf * dS. A sensor glitch usually changes one field only.
    """
    s_va = v * i
    med_p = p.rolling(win, center=True, min_periods=3).median()
    med_s = s_va.rolling(win, center=True, min_periods=3).median()
    pf = (med_p / med_s).where(med_s > 4.8)       # undefined below the current floor
    dev_p, dev_s = p - med_p, s_va - med_s
    pred = pf * dev_s
    err = (dev_p - pred).abs()
    ok = err < np.maximum(COHERENCE_ABS_W, COHERENCE_REL * dev_p.abs())
    big = (dev_p.abs() > COHERENCE_ABS_W) | (dev_s.abs() > 3.0)
    return (ok & pf.notna() & big).to_numpy()


def detect(aligned: pd.DataFrame, win: int = 7, use_physics: bool = True) -> pd.DataFrame:
    """Run the detector bank.

    use_physics=False is the statistical baseline (range + per-field spike test only),
    kept so the contribution of the physical-consistency rules can be measured.
    """
    nodes = list(aligned.columns.get_level_values("node").unique())
    rows: List[dict] = []
    volt = pd.DataFrame({n: aligned[(n, "voltage")] for n in nodes})

    for n in nodes:
        v, i, p = (aligned[(n, f)] for f in ("voltage", "current", "active_power"))

        # 1. range / physical limits -> a corrupted sample, not a real event
        lim = {"voltage": ingest.LIMITS["voltage"], "current": ingest.LIMITS["current"],
               "active_power": ingest.LIMITS["active_power"]}
        for f, s in (("voltage", v), ("current", i), ("active_power", p)):
            lo, hi = lim[f]
            rows += _emit(aligned, n, f, "range", "data_path", ((s < lo) | (s > hi)).to_numpy())

        # 2. spikes: isolated 1-2 sample excursions from the local median
        coh = _coherent_change(v, i, p, win) if use_physics else np.zeros(len(p), bool)
        for f, s in (("voltage", v), ("current", i), ("active_power", p)):
            m = hampel(s, win=win, floor=HAMPEL_FLOOR[f])
            if f != "voltage":
                m = m & ~coh        # a coherent P/S move is a real load fluctuation
            rows += _emit(aligned, n, f, "spike", "undetermined", m)

        if not use_physics:
            continue

        # 3. stuck voltage: the mains reading moves in 0.1 V steps, so a frozen run is a
        #    dead sensor. P and I can repeat legitimately on a steady load, so they are not tested.
        sv = v.diff().eq(0) & v.notna()
        runv = sv.groupby((~sv).cumsum()).cumsum()
        rows += _emit(aligned, n, "voltage", "stuck", "instrument_fault",
                      (runv >= STUCK_V_RUN - 1).to_numpy())

        # 4. identity: real power cannot exceed apparent power V*I
        # A load below ~0.02 A reads 0 A but still shows power, so S is bounded below by
        # V * I_FLOOR when the current field reads 0.
        s_va = v * i.clip(lower=ingest.I_FLOOR_A)
        bad = ((p > s_va * (1 + IDENT_TOL) + IDENT_FLOOR_W) & p.notna() & s_va.notna()).to_numpy()
        rows += _emit(aligned, n, "active_power", "identity", "instrument_fault", bad)

        # 5. voltage vote: all meters sit on one supply, so a lone outlier is a sensor
        # Reference = median of ALL meters including this one. With three meters the median
        # of "the other two" lies halfway to a single bad meter and would blame the healthy
        # ones too; the all-meter median is always a healthy reading when only one is wrong.
        if volt.shape[1] >= 3:
            ref = volt.median(axis=1)
            vote = ((v - ref).abs() > VOTE_TOL_V) & v.notna() & ref.notna()
            rows += _emit(aligned, n, "voltage", "vote", "instrument_fault", vote.to_numpy())

    out = pd.DataFrame(rows, columns=DET_COLUMNS)
    return out.sort_values("start").reset_index(drop=True) if len(out) else out
