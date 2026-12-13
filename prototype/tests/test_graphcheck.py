import pandas as pd

from nsg import graphcheck


def _ev(rows):
    return pd.DataFrame([{"time": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(seconds=t), "node": n,
                          "kind": "step", "direction": "on"} for t, n in rows])


def test_two_misses_in_a_row_alarm_one_miss_does_not():
    # A at 0,1000,2000,3000; B follows after 100 s only the first and last time
    ev = _ev([(0, "a"), (100, "b"), (1000, "a"), (2000, "a"), (3000, "a"), (3100, "b")])
    al = graphcheck.missing_follower_alarms(ev, [("a:on", "b:on", 0.9)], k_min=2)
    assert len(al) == 1 and al.iloc[0]["time"] == pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(seconds=2000)
    ev1 = _ev([(0, "a"), (100, "b"), (1000, "a"), (2000, "a"), (2100, "b")])
    assert len(graphcheck.missing_follower_alarms(ev1, [("a:on", "b:on", 0.9)], k_min=2)) == 0


def test_all_pairs_hit_rate():
    ev = _ev([(0, "a"), (50, "b"), (1000, "a"), (1050, "b")])
    p = {(s, d): h for s, d, h in graphcheck.all_pairs(ev, None, None)}
    assert p[("a:on", "b:on")] == 1.0 and p[("b:on", "a:on")] == 0.0
