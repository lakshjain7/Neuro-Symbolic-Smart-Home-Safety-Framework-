import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nsg import detect, evaluate, inject  # noqa: E402

NODES = ["a", "b", "c"]
FIELDS = ["voltage", "current", "active_power"]


def _aligned(n=120, v=None, i=None, p=None, seed=0):
    """Three nodes on one supply. v/i/p are dicts node -> array (default: quiet loads)."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-12-08 17:00:00", periods=n, freq="20s", tz="Asia/Kolkata")
    mains = 238 + np.cumsum(rng.normal(0, 0.15, n))
    cols = {}
    for k, node in enumerate(NODES):
        vv = np.round(mains + rng.normal(0, 0.08, n), 1)
        ii = np.full(n, [0.081, 0.0, 0.2][k])
        pp = np.round(ii * vv * [0.55, 0.0, 0.5][k], 1)
        cols[(node, "voltage")] = (v or {}).get(node, vv)
        cols[(node, "current")] = (i or {}).get(node, ii)
        cols[(node, "active_power")] = (p or {}).get(node, pp)
        cols[(node, "age_s")] = np.full(n, 2.0)
    df = pd.DataFrame(cols, index=idx)
    df.columns = pd.MultiIndex.from_tuples(df.columns, names=["node", "field"])
    return df


def test_quiet_recording_has_no_detections():
    assert len(detect.detect(_aligned())) == 0


def test_lone_voltage_outlier_is_voted_out():
    al = _aligned()
    al.loc[al.index[40:46], ("b", "voltage")] += 6.0
    det = detect.detect(al)
    d = det[(det["detector"] == "vote")]
    assert len(d) == 1 and d.iloc[0]["node"] == "b" and d.iloc[0]["cause"] == "instrument_fault"


def test_common_voltage_dip_is_not_a_fault():
    # A real load on the shared supply pulls all three meters down together.
    al = _aligned()
    for n in NODES:
        al.loc[al.index[40:46], (n, "voltage")] -= 8.0
    det = detect.detect(al)
    assert len(det[det["detector"] == "vote"]) == 0


def test_power_spike_with_unchanged_current_is_flagged():
    al = _aligned()
    al.loc[al.index[50], ("a", "active_power")] += 40.0
    det = detect.detect(al)
    assert ((det["node"] == "a") & (det["field"] == "active_power")).any()


def test_coherent_load_fluctuation_is_not_flagged():
    # Current and power rise together at the load's power factor: a real wobble.
    al = _aligned()
    v = al[("c", "voltage")].iloc[50]
    al.loc[al.index[50], ("c", "current")] = 0.2 + 0.12
    al.loc[al.index[50], ("c", "active_power")] = round(0.32 * v * 0.5, 1)
    det = detect.detect(al)
    assert len(det[det["node"] == "c"]) == 0


def test_power_above_apparent_power_fails_identity():
    al = _aligned()
    al.loc[al.index[60:63], ("a", "active_power")] = 60.0     # V*I is about 19 VA
    det = detect.detect(al)
    assert (det["detector"] == "identity").any()


def test_small_power_with_zero_current_is_not_an_identity_fault():
    # Real: 2.4-3.0 W while the current field reads 0 (below the 0.02 A floor).
    al = _aligned()
    al[("b", "active_power")] = 2.7
    det = detect.detect(al)
    assert len(det[det["detector"] == "identity"]) == 0


def test_frozen_voltage_is_stuck():
    al = _aligned()
    al.loc[al.index[30:42], ("a", "voltage")] = al[("a", "voltage")].iloc[29]
    det = detect.detect(al)
    assert ((det["detector"] == "stuck") & (det["node"] == "a")).any()


def test_range_violation_is_data_path():
    al = _aligned()
    al.loc[al.index[70], ("a", "voltage")] = 999.0
    det = detect.detect(al)
    r = det[det["detector"] == "range"]
    assert len(r) >= 1 and (r["cause"] == "data_path").all()


def test_physics_off_is_the_stats_baseline():
    al = _aligned()
    al.loc[al.index[40:46], ("b", "voltage")] += 6.0       # only the vote rule can see this
    base = detect.detect(al, use_physics=False)
    assert not (base["detector"] == "vote").any()


# ------------------------------------------------------------------ inject

def test_inject_never_modifies_the_clean_copy_and_labels_match():
    al = _aligned()
    before = al.copy()
    plan = inject.plan_faults(al, n=6, seed=3)
    bad, lab = inject.inject(al, plan, seed=3)
    pd.testing.assert_frame_equal(al, before)
    assert len(lab) == len(plan) and (lab["source"] == "injected").all()
    for f, (_, row) in zip(plan, lab.iterrows()):
        seg = slice(f.start, f.start + f.length)
        changed = (bad[(f.node, f.field)].iloc[seg] != al[(f.node, f.field)].iloc[seg]).any()
        assert changed or f.fault == "stuck", f"{f.fault} on {f.node}.{f.field} changed nothing"


def test_plan_is_reproducible_and_non_overlapping():
    al = _aligned()
    a = inject.plan_faults(al, n=6, seed=9)
    b = inject.plan_faults(al, n=6, seed=9)
    assert [(x.node, x.field, x.fault, x.start) for x in a] == [(x.node, x.field, x.fault, x.start) for x in b]
    spans = sorted((f.start, f.start + f.length) for f in a)
    assert all(spans[k][1] <= spans[k + 1][0] for k in range(len(spans) - 1))


def test_multiplicative_faults_only_where_the_field_is_nonzero():
    al = _aligned()                                # node b is idle: current and power are 0
    for seed in range(20):
        for f in inject.plan_faults(al, n=8, seed=seed, faults=["zero", "field_corrupt"]):
            if f.node == "b":
                assert f.field == "voltage"


def test_stuck_is_only_injected_on_voltage():
    al = _aligned()
    for seed in range(10):
        for f in inject.plan_faults(al, n=8, seed=seed, faults=["stuck"]):
            assert f.field == "voltage"


# ---------------------------------------------------------------- evaluate

def _lab(rows):
    return pd.DataFrame([{"start": pd.Timestamp(s), "end": pd.Timestamp(e), "node": n, "field": "x",
                          "fault": "spike", "magnitude": 1, "source": "injected"} for s, e, n in rows])


def _det(rows):
    return pd.DataFrame([{"start": pd.Timestamp(s), "end": pd.Timestamp(e), "node": n, "field": "x",
                          "detector": "d", "cause": "c"} for s, e, n in rows], columns=detect.DET_COLUMNS)


def test_event_level_scoring_counts_hits_misses_and_false_alarms():
    lab = _lab([("2026-12-08 17:00:00", "2026-12-08 17:01:00", "a"),
                ("2026-12-08 17:10:00", "2026-12-08 17:11:00", "a")])
    det = _det([("2026-12-08 17:00:20", "2026-12-08 17:00:20", "a"),      # hit
                ("2026-12-08 17:30:00", "2026-12-08 17:30:20", "a")])     # false alarm
    s = evaluate.score(det, lab, hours=1.0)
    assert (s["detected"], s["missed"], s["false_alarms"]) == (1, 1, 1)
    assert s["recall"] == 0.5 and s["precision"] == 0.5
    assert s["false_alarms_per_hour"] == 1.0


def test_detection_on_the_wrong_node_does_not_count():
    lab = _lab([("2026-12-08 17:00:00", "2026-12-08 17:01:00", "a")])
    det = _det([("2026-12-08 17:00:20", "2026-12-08 17:00:40", "b")])
    s = evaluate.score(det, lab)
    assert s["detected"] == 0 and s["false_alarms"] == 1


def test_one_hit_does_not_credit_a_long_anomaly_beyond_it():
    # Point-adjusted scoring would count a long label as fully covered by one hit.
    # Here a label is simply detected or not, and the latency is the first hit's delay.
    lab = _lab([("2026-12-08 17:00:00", "2026-12-08 17:10:00", "a")])
    det = _det([("2026-12-08 17:05:00", "2026-12-08 17:05:00", "a")])
    s = evaluate.score(det, lab)
    assert s["detected"] == 1 and s["median_latency_s"] == 300.0


def test_clean_recording_reports_only_false_alarms():
    det = _det([("2026-12-08 17:00:20", "2026-12-08 17:00:20", "a")])
    s = evaluate.score(det, _lab([]).reindex(columns=inject.LABEL_COLUMNS), hours=0.5)
    assert s["false_alarms"] == 1 and s["false_alarms_per_hour"] == 2.0
