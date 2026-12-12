import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nsg import relations as rel  # noqa: E402

T0 = pd.Timestamp("2026-12-08 08:00:00", tz="Asia/Kolkata")
SPAN = 6 * 3600.0
T1 = T0 + pd.Timedelta(seconds=SPAN)


def _ev(rows):
    df = pd.DataFrame(rows, columns=["t", "node", "direction"])
    df["time"] = T0 + pd.to_timedelta(df["t"], unit="s")
    df["kind"] = "step"
    return df.sort_values("time").reset_index(drop=True)


def _poisson(rng, mean_gap, span=SPAN):
    t, out = rng.exponential(mean_gap), []
    while t < span:
        out.append(t)
        t += rng.exponential(mean_gap)
    return np.array(out)


def _planted(seed, p=0.8, delay=120.0, jitter=15.0):
    rng = np.random.default_rng(seed)
    a = _poisson(rng, 600)
    rows = [(t, "a", "on") for t in a]
    for t in a:
        if rng.random() < p:
            rows.append((t + delay + rng.normal(0, jitter), "b", "on"))
    rows += [(t, "b", "on") for t in _poisson(rng, 1500)]      # background B events
    rows += [(t, "c", "on") for t in _poisson(rng, 700)]        # independent C
    return _ev([r for r in rows if r[0] < SPAN])


def test_planted_sequence_is_recovered_with_delay_and_probability():
    ev = _planted(1)
    edges = rel.learn_relations(ev, T0, T1, seed=3)
    seq = edges[(edges["kind"] == "sequence") & (edges["src"] == "a:on") & (edges["dst"] == "b:on")]
    assert len(seq) == 1
    e = seq.iloc[0]
    assert abs(e["delay_s"] - 120) < 20
    assert e["prob"] > 0.6
    assert e["lift"] > 2


def test_independent_stream_c_gets_no_edge_to_or_from_a():
    ev = _planted(2)
    edges = rel.learn_relations(ev, T0, T1, seed=4)
    bad = edges[((edges["src"] == "a:on") & (edges["dst"] == "c:on")) |
                ((edges["src"] == "c:on") & (edges["dst"] == "a:on"))]
    assert len(bad) == 0


def test_null_scenario_false_edge_rate_is_controlled():
    # Three independent streams: with q < 0.05 almost no edge should survive.
    false_runs = 0
    for seed in range(20):
        rng = np.random.default_rng(100 + seed)
        rows = []
        for n in "abc":
            rows += [(t, n, "on") for t in _poisson(rng, 600)]
        edges = rel.learn_relations(_ev(rows), T0, T1, seed=seed, n_perm=200)
        false_runs += int(len(edges[edges["kind"] == "sequence"]) > 0)
    assert false_runs <= 3, f"{false_runs}/20 null runs produced a sequence edge"


def _blocks(starts, dur):
    rows = []
    for s in starts:
        rows += [(s, None, "on"), (s + dur, None, "off")]
    return rows


def _with_node(rows, node):
    return [(t, node, d) for t, _, d in rows]


def test_exclusion_detected_when_streams_never_overlap():
    # Randomly timed ON blocks; b is only placed where a is OFF. (Strictly periodic
    # schedules cannot reach significance: a shifted copy of a periodic pattern is
    # often also non-overlapping. Schedules must be randomised, which the scheduler does.)
    rng = np.random.default_rng(11)
    a_iv = []
    t = rng.exponential(500)
    while t < SPAN - 600:
        d = rng.uniform(300, 600)
        a_iv.append((t, t + d))
        t += d + rng.exponential(700)
    b_iv = []
    while len(b_iv) < len(a_iv):
        s0 = rng.uniform(0, SPAN - 600)
        d = rng.uniform(300, 600)
        if all(s0 + d < x or s0 > y for x, y in a_iv) and all(s0 + d < x or s0 > y for x, y in b_iv):
            b_iv.append((s0, s0 + d))
    a = _with_node(sum([[(x, None, "on"), (y, None, "off")] for x, y in a_iv], []), "a")
    b = _with_node(sum([[(x, None, "on"), (y, None, "off")] for x, y in b_iv], []), "b")
    edges = rel.learn_relations(_ev(a + b), T0, T1, seed=5)
    ex = edges[edges["kind"] == "exclusion"]
    assert len(ex) == 1 and ex.iloc[0]["overlap_ratio"] < 0.2


def test_parallel_detected_when_b_follows_a_closely():
    rng = np.random.default_rng(7)
    starts = np.sort(rng.uniform(0, SPAN - 900, 12))
    starts = starts[np.insert(np.diff(starts) > 700, 0, True)]
    a = _with_node(_blocks(starts, 400), "a")
    b = _with_node(_blocks(starts + 40, 400), "b")
    edges = rel.learn_relations(_ev(a + b), T0, T1, seed=6)
    par = edges[edges["kind"] == "parallel"]
    assert len(par) == 1 and par.iloc[0]["overlap_ratio"] > 2


def test_adjacency_signs_and_shape():
    ev = _planted(1)
    edges = rel.learn_relations(ev, T0, T1, seed=3)
    A = rel.adjacency(edges, ["a", "b", "c"])
    assert A.shape == (3, 3)
    assert A[0, 1] > 0.3          # a -> b
    assert A[1, 0] == 0           # directed: b -> a not learned


def test_no_events_returns_empty():
    ev = _ev([(10.0, "a", "on")])
    assert len(rel.learn_relations(ev, T0, T1)) == 0


def test_edges_ending_in_off_are_marked_as_echoes_and_skipped_in_adjacency():
    # b ON follows a ON; a long shared duration also lines up the ends (a off -> b off).
    rng = np.random.default_rng(21)
    rows = []
    for t in _poisson(rng, 700):
        dur = rng.uniform(200, 500)
        rows += [(t, "a", "on"), (t + dur, "a", "off")]
        if rng.random() < 0.9:
            d2 = dur + rng.normal(0, 20)
            rows += [(t + 100 + rng.normal(0, 10), "b", "on"), (t + 100 + d2, "b", "off")]
    ev = _ev([r for r in rows if r[0] < SPAN])
    edges = rel.learn_relations(ev, T0, T1, seed=2)
    seq = edges[edges["kind"] == "sequence"]
    assert (seq[seq["dst"].str.endswith(":on")]["role"] == "trigger").all()
    assert (seq[seq["dst"].str.endswith(":off")]["role"] == "echo").all()
    assert (seq["role"] == "echo").any(), "the a-off -> b-off echo should have been found and labelled"
    # Sequence edges only: the parallel edge found in this scenario is symmetric by design.
    A = rel.adjacency(edges[edges["kind"] == "sequence"], ["a", "b"])
    assert A[0, 1] > 0.6          # the a:on -> b:on trigger
    assert A[1, 0] == 0           # the b:on -> a:off echo is not a b -> a relation
    # and a parallel edge does show up, as two-way weight
    Ap = rel.adjacency(edges[edges["kind"] == "parallel"], ["a", "b"])
    assert Ap[0, 1] == Ap[1, 0] > 0


def _periodic_protocol(seed, planted, n=12, period=310.0):
    """A repeating trial rhythm (period ~5 min). planted: B follows A by 65-123 s."""
    t0 = pd.Timestamp("2026-12-12 13:00", tz="Asia/Kolkata")
    r = np.random.default_rng(seed)
    a = np.arange(n) * period + 30 + r.uniform(-40, 40, n)
    b = a + r.uniform(65, 123, n) if planted else np.arange(n) * period + r.uniform(0, period, n)
    rows = [(t0 + pd.Timedelta(seconds=float(t)), "A", "step", "on") for t in a]
    rows += [(t0 + pd.Timedelta(seconds=float(t)), "B", "step", "on") for t in b]
    ev = pd.DataFrame(rows, columns=["time", "node", "kind", "direction"])
    return ev, t0, t0 + pd.Timedelta(seconds=n * period + 200)


def _p_ab(seed, planted, null):
    ev, t0, t1 = _periodic_protocol(seed, planted)
    sq = rel.learn_sequences(ev, t0, t1, n_perm=300, seed=seed, null=null, jitter_s=150.0)
    return float(sq[(sq.src == "A:on") & (sq.dst == "B:on")].p.iloc[0])


def test_jitter_null_recovers_a_planted_delay_inside_a_periodic_protocol():
    ps = np.array([_p_ab(s, True, "jitter") for s in range(10)])
    assert np.mean(ps < 0.05) >= 0.8


def test_jitter_null_does_not_invent_a_relation_in_a_periodic_protocol():
    ps = np.array([_p_ab(s, False, "jitter") for s in range(20)])
    assert np.mean(ps < 0.05) <= 0.15
