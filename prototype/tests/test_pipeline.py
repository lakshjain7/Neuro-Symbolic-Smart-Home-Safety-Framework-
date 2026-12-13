import pandas as pd

from nsg import pipeline


def test_unify_puts_three_alarm_types_in_one_sorted_table():
    t = lambda s: pd.Timestamp("2026-01-01 00:00", tz="UTC") + pd.Timedelta(seconds=s)
    faults = pd.DataFrame([{"start": t(50), "end": t(60), "node": "a", "field": "voltage", "detector": "stuck", "cause": "instrument_fault"}])
    missing = pd.DataFrame([{"src": "a:on", "dst": "b:on", "time": t(10), "surprise": 4.6}])
    out = pipeline.unify(faults, missing, [t(30)])
    assert list(out["type"]) == ["broken_pattern", "unusual_for_hour", "fault"]
    assert out.iloc[2]["cause"] == "instrument_fault" and out.iloc[0]["node"] == "b"


def test_unify_empty_inputs():
    empty_f = pd.DataFrame(columns=["start", "end", "node", "field", "detector", "cause"])
    empty_m = pd.DataFrame(columns=["src", "dst", "time", "surprise"])
    assert len(pipeline.unify(empty_f, empty_m, [])) == 0
