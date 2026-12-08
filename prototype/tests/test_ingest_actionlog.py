import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nsg import ingest, actionlog  # noqa: E402

TZ = "Asia/Kolkata"


def _frame(times, current, power, voltage=230.0, energy=None):
    n = len(times)
    return pd.DataFrame({
        "time": times,
        "voltage": np.full(n, voltage),
        "current": current,
        "active_power": power,
        "apparent_power": np.zeros(n),
        "reactive_power": np.zeros(n),
        "power_factor": np.ones(n),
        "frequency": np.full(n, 50.0),
        "energy": energy if energy is not None else np.zeros(n),
    })


def _times(start, n, step=20):
    return [pd.Timestamp(start) + pd.Timedelta(seconds=step * i) for i in range(n)]


def test_load_channel_localises_and_sorts():
    t = _times("2026-12-08 16:00:00", 3)
    df = _frame([t[2], t[0], t[1]], [0, 0, 0], [0, 0, 0])
    out = ingest.load_channel(df, "pzem1")
    assert out.index.is_monotonic_increasing
    assert str(out.index.tz) == TZ


def test_quality_flags_range_and_power_without_current():
    t = _times("2026-12-08 16:00:00", 4)
    df = _frame(t, [0.0, 0.0, 0.07, 12.0], [0.7, 25.0, 9.0, 100.0])
    fl = ingest.quality_flags(ingest.load_channel(df, "n"))
    # 0.7 W at 0 A is the known meter offset: not flagged. 25 W at 0 A is.
    assert list(fl["power_without_current"]) == [False, True, False, False]
    assert fl["range_current"].iloc[3]
    assert not fl["range_current"].iloc[2]


def test_small_load_below_current_floor_is_not_flagged():
    # Observed on a real idle charger: 2.4-3.0 W while the current field reads 0.
    t = _times("2026-12-08 17:00:00", 3)
    df = _frame(t, [0.0, 0.0, 0.0], [2.4, 3.0, 5.5], voltage=240.0)
    fl = ingest.quality_flags(ingest.load_channel(df, "n"))
    assert list(fl["power_without_current"]) == [False, False, False]


def test_energy_regress_and_repeat():
    t = _times("2026-12-08 16:00:00", 7)
    df = _frame(t, [0.07] * 7, [9.0] * 7, energy=[5, 6, 5, 5, 5, 5, 5])
    fl = ingest.quality_flags(ingest.load_channel(df, "n"))
    assert fl["energy_regress"].iloc[2]
    # Identical non-idle vector for a run: flagged once the run reaches REPEAT_RUN.
    assert list(fl["repeat"]) == [False, False, False, False, True, True, True]


def test_single_exact_repeat_is_normal_for_a_steady_load():
    # A real steady speaker repeats (V, I, P) exactly now and then at this resolution.
    t = _times("2026-12-08 16:00:00", 6)
    df = _frame(t, [0.081] * 6, [10.0] * 6, voltage=240.0)
    df.loc[[1, 3, 4], "voltage"] = [240.2, 240.4, 240.1]  # voltage moves between repeats
    fl = ingest.quality_flags(ingest.load_channel(df, "n"))
    assert not fl["repeat"].any()


def test_idle_zero_rows_are_not_repeat_flags():
    t = _times("2026-12-08 16:00:00", 4)
    df = _frame(t, [0.0] * 4, [0.0] * 4)
    fl = ingest.quality_flags(ingest.load_channel(df, "n"))
    assert not fl["repeat"].any()


def test_align_never_forward_fills():
    t1 = _times("2026-12-08 16:00:00", 6)
    t2 = [x + pd.Timedelta(seconds=3) for x in t1[:3]] + [x + pd.Timedelta(seconds=3) for x in t1[5:]]
    f1 = ingest.load_channel(_frame(t1, [0.1] * 6, [5.0] * 6), "a")
    f2 = ingest.load_channel(_frame(t2, [0.2] * 4, [6.0] * 4), "b")
    al = ingest.align({"a": f1, "b": f2}, step_s=20, tol_s=10)
    miss = ingest.missing_mask(al)
    assert miss["a"].sum() == 0
    assert miss["b"].sum() >= 2                      # the 3..4 slots have no b sample
    assert al[("b", "age_s")].dropna().max() <= 10   # nothing used beyond tolerance
    assert al[("b", "active_power")][miss["b"]].isna().all()


def test_common_gap_vs_single_gap():
    base = _times("2026-12-08 16:00:00", 30)
    cut = [t for i, t in enumerate(base) if not 10 <= i < 20]  # 200 s outage
    a = ingest.load_channel(_frame(cut, [0.1] * len(cut), [5.0] * len(cut)), "a")
    b = ingest.load_channel(_frame(cut, [0.1] * len(cut), [5.0] * len(cut)), "b")
    c_times = [t for i, t in enumerate(base) if not 22 <= i < 28]  # only c is silent, 120 s
    c = ingest.load_channel(_frame(c_times, [0.1] * len(c_times), [5.0] * len(c_times)), "c")
    gaps = ingest.find_gaps({"a": a, "b": b, "c": c}, min_gap_s=60)
    common = [g for g in gaps if g.common]
    single = [g for g in gaps if not g.common]
    assert len(common) >= 1 and set(common[0].nodes) >= {"a", "b"}
    assert any(g.nodes == ("c",) for g in single)


def test_action_log_roundtrip_and_validation(tmp_path):
    p = tmp_path / "s" / "actions.csv"
    lg = actionlog.ActionLog(str(p), tz=TZ)
    lg.log("action", node=3, device="speaker", action="on")
    lg.log("main_off")
    lg.log("main_on")
    with pytest.raises(ValueError):
        lg.log("action", node=1, action="toggle")
    with pytest.raises(ValueError):
        lg.log("bogus")
    df = actionlog.read_log(str(p))
    assert list(df["kind"]) == ["action", "main_off", "main_on"]
    assert df["ts"].is_monotonic_increasing
    assert len(actionlog.action_events(df)) == 1


def test_gap_labelled_operator_power_cut(tmp_path):
    lg = actionlog.ActionLog(str(tmp_path / "a.csv"), tz=TZ)
    t0 = pd.Timestamp("2026-12-08 16:44:30", tz=TZ)
    lg.log("main_off", ts=(t0 + pd.Timedelta(seconds=10)).to_pydatetime())
    lg.log("main_on", ts=(t0 + pd.Timedelta(seconds=150)).to_pydatetime())
    log = actionlog.read_log(str(tmp_path / "a.csv"))
    explained = ingest.Gap(t0, t0 + pd.Timedelta(seconds=175), ("a", "b", "c"))
    stray = ingest.Gap(t0 + pd.Timedelta(hours=2), t0 + pd.Timedelta(hours=2, seconds=200), ("a", "b", "c"))
    single = ingest.Gap(t0 + pd.Timedelta(hours=3), t0 + pd.Timedelta(hours=3, seconds=200), ("b",))
    out = actionlog.label_gaps([explained, stray, single], log)
    assert [o["cause"] for o in out] == ["operator_power_cut", "unexplained_common", "unexplained_single"]


def test_unmatched_main_off_is_capped(tmp_path):
    lg = actionlog.ActionLog(str(tmp_path / "a.csv"), tz=TZ)
    t0 = pd.Timestamp("2026-12-08 10:00:00", tz=TZ)
    lg.log("main_off", ts=t0.to_pydatetime())
    log = actionlog.read_log(str(tmp_path / "a.csv"))
    far = ingest.Gap(t0 + pd.Timedelta(hours=5), t0 + pd.Timedelta(hours=5, seconds=300), ("a", "b", "c"))
    assert actionlog.label_gaps([far], log)[0]["cause"] == "unexplained_common"
