import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nsg import events, ingest  # noqa: E402


def _chan(rows, start="2026-12-08 17:00:00", step=20, offsets=None):
    """rows: list of (voltage, current, power). Times spaced by step seconds."""
    n = len(rows)
    t = [pd.Timestamp(start) + pd.Timedelta(seconds=(offsets[i] if offsets else step * i)) for i in range(n)]
    df = pd.DataFrame({
        "time": t,
        "voltage": [r[0] for r in rows],
        "current": [r[1] for r in rows],
        "active_power": [r[2] for r in rows],
        "apparent_power": 0.0, "reactive_power": 0.0, "power_factor": 1.0,
        "frequency": 50.0, "energy": 0.0,
    })
    return ingest.load_channel(df, "n")


# Real readings, pzem2 and pzem1 on 2026-12-08 (V, A, W)
PZEM2_ON = [(240.9, 0, 0)] * 5 + [(240.2, 0.086, 11.0), (240.3, 0.085, 11.2), (240.7, 0.086, 11.1), (240.8, 0.084, 11.3)]
PZEM3_FLAT = [(240.5 + 0.1 * (i % 3), 0.081, 10.0) for i in range(20)]
# Idle charger straddling the 0.02 A floor: current flips 0 <-> 0.02, power stays ~2.7 W
PZEM1_FLOOR = [(240.8, 0.0 if i % 2 else 0.02, 2.7 + 0.1 * (i % 3)) for i in range(20)]
# Real bump on pzem1 (17:22:41 .. 17:24:42): a phone connected for ~2 minutes
PZEM1_BUMP = [(241.6, 0.026, 3.6), (241.1, 0.029, 2.9), (241.3, 0.045, 5.6), (241.3, 0.063, 7.9),
              (241.1, 0.046, 6.0), (240.4, 0.022, 3.0), (240.5, 0.02, 2.8), (240.8, 0.02, 2.8)]


def test_step_on_found_with_size():
    ev = events.detect_events(_chan(PZEM2_ON), "pzem2")
    assert len(ev) == 1
    e = ev.iloc[0]
    assert e["kind"] == "step" and e["direction"] == "on"
    assert abs(e["dP"] - 11.0) < 0.5
    assert 0.4 < e["pf_est"] < 0.7          # a switching supply, not the kettle (pf 1)


def test_flat_load_has_no_events():
    assert len(events.detect_events(_chan(PZEM3_FLAT), "pzem3")) == 0


def test_current_floor_flicker_is_not_an_event():
    # The current field flips between 0 and 0.02 A while real power is steady.
    # S = V*I jumps by about 4.8 VA each time; P does not move. It must not fire.
    ev = events.detect_events(_chan(PZEM1_FLOOR), "pzem1", thr_s_va=6.0)
    assert len(ev) == 0


def test_real_bump_gives_up_then_down():
    rows = [(241.1, 0.02, 2.8)] * 4 + PZEM1_BUMP + [(240.8, 0.02, 2.8)] * 4
    ev = events.detect_events(_chan(rows), "pzem1", thr_s_va=6.0)
    dirs = list(ev["direction"])
    assert "on" in dirs and "off" in dirs
    up = ev[ev["direction"] == "on"].iloc[0]
    assert 3.0 < up["dP"] < 7.0


def test_single_sample_blip_is_a_spike():
    rows = [(240.5, 0.02, 2.7)] * 4 + [(240.5, 0.02, 40.0)] + [(240.5, 0.02, 2.7)] * 4
    ev = events.detect_events(_chan(rows), "n")
    assert list(ev["kind"]) == ["spike"]
    assert ev.iloc[0]["dP"] > 30


def test_level_change_across_a_gap_is_not_a_normal_step():
    off = [(240.0, 0.0, 0.0)] * 4
    on = [(240.0, 0.08, 10.0)] * 4
    offsets = [20 * i for i in range(4)] + [80 + 200 + 20 * i for i in range(4)]  # 200 s outage
    ev = events.detect_events(_chan(off + on, offsets=offsets), "n")
    assert list(ev["kind"]) == ["gap_jump"]
    assert ev.iloc[0]["gap_s"] > 150


def test_step_down_direction():
    rows = [(240.0, 0.086, 11.0)] * 5 + [(240.0, 0.0, 0.0)] * 5
    ev = events.detect_events(_chan(rows), "n")
    assert len(ev) == 1 and ev.iloc[0]["direction"] == "off" and ev.iloc[0]["dP"] < -10


def test_concat_events_skips_empty_frames_and_keeps_tz():
    on = events.detect_events(_chan(PZEM2_ON), "pzem2")
    flat = events.detect_events(_chan(PZEM3_FLAT), "pzem3")
    assert len(flat) == 0
    both = events.concat_events([on, flat])
    assert len(both) == 1
    assert str(both["time"].dt.tz) == "Asia/Kolkata"
    assert len(events.concat_events([flat, flat])) == 0


def test_coherent_short_load_pulse_is_on_then_off_not_a_spike():
    # a 60 s appliance run is two samples at 20 s spacing: P and S rise together at pf ~0.76
    idle = [(241.0, 0.0, 0.4)] * 4
    run = [(241.0, 1.25, 229.0), (241.0, 1.0, 180.0)]
    ev = events.detect_events(_chan(idle + run + idle), "pzem3")
    assert set(ev["kind"]) == {"step"}
    assert list(ev["direction"]) == ["on", "off"]
    assert ev.iloc[0]["dP"] > 200


def test_power_only_glitch_stays_a_spike():
    # P jumps while I and V are unchanged: not a physical load, so not an on/off pair
    rows = [(240.5, 0.5, 60.0)] * 4 + [(240.5, 0.5, 400.0)] + [(240.5, 0.5, 60.0)] * 4
    ev = events.detect_events(_chan(rows), "n")
    assert list(ev["kind"]) == ["spike"]


def _noisy_steady(n, level, sigma, seed):
    r = np.random.default_rng(seed)
    return [(240.0, 0.05, float(level + r.normal(0, sigma))) for _ in range(n)]


def test_level_shift_finds_a_step_that_single_difference_misses():
    # step of +3.5 W on 10 W with sample noise 0.84 W: about 2.9 sigma for one difference,
    # about 5 sigma for 3-sample window means
    hits_shift, hits_step = 0, 0
    for seed in range(30):
        rows = _noisy_steady(40, 10.0, 0.84, seed) + _noisy_steady(40, 13.5, 0.84, seed + 100)
        ch = _chan(rows)
        s = events.detect_level_shifts(ch, "n", k=3.0)
        near = s[(s["direction"] == "on")]
        hits_shift += int(len(near) >= 1 and abs((near["time"].iloc[0] - ch.index[40]).total_seconds()) <= 40)
        e = events.detect_events(ch, "n")
        hits_step += int(len(e[e["kind"] == "step"]) >= 1)
    assert hits_shift >= 24 and hits_shift > hits_step


def test_level_shift_is_quiet_on_pure_noise():
    total = 0
    for seed in range(20):
        total += len(events.detect_level_shifts(_chan(_noisy_steady(60, 10.0, 0.84, seed)), "n", k=3.0))
    assert total <= 6  # at most a few false alarms in 1200 samples


def test_level_shift_skips_windows_that_cross_a_data_gap():
    rows = _noisy_steady(8, 10.0, 0.3, 1) + _noisy_steady(8, 14.0, 0.3, 2)
    offsets = [20 * i for i in range(8)] + [160 + 400 + 20 * i for i in range(8)]  # 400 s outage in the middle
    assert len(events.detect_level_shifts(_chan(rows, offsets=offsets), "n", k=3.0)) == 0


def test_merge_bursts_joins_a_pause_but_keeps_separate_runs():
    def ev(times, dirs, dps):
        t0 = pd.Timestamp("2026-12-12 14:00:00", tz="Asia/Kolkata")
        return pd.DataFrame({"time": [t0 + pd.Timedelta(seconds=s) for s in times], "node": "m", "kind": "step",
                             "direction": dirs, "dP": dps})
    # one run with a 20 s pause: on, off, on, off  ->  on ... off
    one = ev([0, 30, 50, 90], ["on", "off", "on", "off"], [225, -225, 225, -225])
    out = events.merge_bursts(one, max_off_s=45)
    assert list(out["direction"]) == ["on", "off"] and out["time"].iloc[1] == one["time"].iloc[3]
    # two runs separated by 100 s stay separate
    two = ev([0, 60, 160, 220], ["on", "off", "on", "off"], [225, -225, 225, -225])
    assert len(events.merge_bursts(two, max_off_s=45)) == 4
    # a pause followed by a very different size is not merged
    odd = ev([0, 30, 50, 90], ["on", "off", "on", "off"], [225, -225, 20, -20])
    assert len(events.merge_bursts(odd, max_off_s=45)) == 4
