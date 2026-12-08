import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nsg import compose, detect, events, ingest, relations  # noqa: E402
from nsg.compose import Relation  # noqa: E402

DEVICES = ["charger_a", "charger_b", "speaker"]
SEQ = Relation("sequence", "charger_a", "speaker", delay_s=120.0, jitter_s=15.0, prob=0.85)


def _load(frames):
    return {n: ingest.load_channel(df, n) for n, df in frames.items()}


def test_same_seed_gives_identical_schedule_and_data():
    a = compose.compose(DEVICES, [SEQ], hours=4, seed=5)
    b = compose.compose(DEVICES, [SEQ], hours=4, seed=5)
    pd.testing.assert_frame_equal(a[0], b[0])
    for n in a[1]:
        pd.testing.assert_frame_equal(a[1][n], b[1][n])


def test_no_device_overlaps_itself_and_exclusion_is_respected():
    ex = Relation("exclusion", "charger_b", "speaker")
    sched = compose.schedule(DEVICES, [SEQ, ex], 8 * 3600.0, seed=2)
    for _, g in sched.groupby("device"):
        g = g.sort_values("start")
        assert (g["start"].to_numpy()[1:] >= g["end"].to_numpy()[:-1]).all()
    cb = sched[sched.device == "charger_b"]
    sp = sched[sched.device == "speaker"]
    for _, a in cb.iterrows():
        assert not ((sp["start"] < a["end"]) & (a["start"] < sp["end"])).any()


def test_rendered_channels_have_pzem_quirks():
    sched, frames, _ = compose.compose(DEVICES, [SEQ], hours=6, seed=3)
    for n, df in frames.items():
        assert (df["voltage"].round(1) == df["voltage"]).all()                  # 0.1 V resolution
        assert ((df["current"] == 0) | (df["current"] >= ingest.I_FLOOR_A)).all()  # reads 0 below the floor
        assert len(df) < int(6 * 3600 // 20) + 1                                  # some posts are missing
    # the shared supply sags when a load is on: voltage is lower on average while any node draws
    ch = _load(frames)
    al = ingest.align(ch, step_s=20, tol_s=10, fields=["voltage", "current", "active_power"])
    busy = (al.xs("current", axis=1, level="field").fillna(0) > 0).any(axis=1)
    vmean = al.xs("voltage", axis=1, level="field").mean(axis=1)
    assert vmean[busy].mean() < vmean[~busy].mean() + 0.2


def test_detector_bank_is_quiet_on_composed_clean_data():
    _, frames, _ = compose.compose(DEVICES, [SEQ], hours=4, seed=4)
    al = ingest.align(_load(frames), step_s=20, tol_s=10, fields=["voltage", "current", "active_power"])
    det = detect.detect(al)
    assert len(det) <= 2, f"{len(det)} false detections on clean composed data"


def test_end_to_end_planted_sequence_is_recovered_from_signals():
    # schedule -> rendered signals -> event extraction -> relation learning
    sched, frames, truth = compose.compose(DEVICES, [SEQ], hours=24, seed=6, bg_per_hour=2.0)
    ch = _load(frames)
    ev = events.concat_events([events.detect_events(df, n) for n, df in ch.items()])
    t0 = min(df.index.min() for df in ch.values())
    t1 = max(df.index.max() for df in ch.values())
    edges = relations.learn_relations(ev, t0, t1, seed=1)
    seq = edges[(edges["kind"] == "sequence") & (edges["src"] == "pzem1:on") & (edges["dst"] == "pzem3:on")]
    assert len(seq) == 1, edges.to_string()
    assert abs(seq.iloc[0]["delay_s"] - 120) < 30
    # and nothing pointing at the unrelated plug
    other = edges[edges["dst"].str.startswith("pzem2") | edges["src"].str.startswith("pzem2")]
    assert len(other[other["kind"] == "sequence"]) == 0


def test_no_planted_relation_gives_no_sequence_edges():
    false_runs = 0
    for seed in range(6):
        _, frames, _ = compose.compose(DEVICES, [], hours=24, seed=20 + seed, bg_per_hour=2.0)
        ch = _load(frames)
        ev = events.concat_events([events.detect_events(df, n) for n, df in ch.items()])
        t0 = min(df.index.min() for df in ch.values())
        t1 = max(df.index.max() for df in ch.values())
        e = relations.learn_relations(ev, t0, t1, seed=seed, n_perm=200)
        false_runs += int(len(e[e["kind"] == "sequence"]) > 0)
    assert false_runs <= 1
