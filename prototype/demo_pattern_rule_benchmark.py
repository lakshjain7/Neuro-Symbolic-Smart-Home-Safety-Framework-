"""[synthetic benchmark] The learned pattern graph used as a detector: does a learned follower B fail to follow its trigger A?
Same home, same 60 injected anomalies as demo_graph_transformer.py. usage: python demo_pattern_rule_benchmark.py"""
import numpy as np, pandas as pd
from nsg import synth_home as sh, relations, graphcheck

DAYS, TR, VA = 26, 16 * 1440, 19 * 1440
home = sh.simulate(DAYS, seed=11)
test_home, anoms = sh.inject(home, VA, DAYS * 1440, per_kind=12, seed=5)
t0 = pd.Timestamp("2026-01-01", tz="UTC")

def events(P, lo, hi):
    on = P[lo:hi] > 0.5 * sh.POWER[None]                 # state read from the measured power, as a meter would
    rows = []
    for d in range(sh.N):
        x = on[:, d].astype(int); ch = np.flatnonzero(np.diff(x) != 0) + 1
        rows += [(t0 + pd.Timedelta(minutes=int(lo + i)), f"n{d}", "up" if x[i] > x[i - 1] else "down", "step") for i in ch]
    return pd.DataFrame(rows, columns=["time", "node", "direction", "kind"])

ev_tr = events(home.P, 0, TR)
ed = relations.learn_sequences(ev_tr, t0, t0 + pd.Timedelta(minutes=TR), window_s=900, min_lag_s=60, min_src=20, n_perm=600, null="jitter", jitter_s=600, seed=1)
ed = ed[(ed.q < 0.05) & (ed.lift >= 1.5) & ed.src.str.endswith(":up") & ed.dst.str.endswith(":up")]
edges = [(r.src, r.dst, float(r.prob)) for r in ed.itertuples()]
print("learned edges (A -> B, follow probability p):", [(sh.NAMES[int(a.split(':')[0][1:])], sh.NAMES[int(b.split(':')[0][1:])], round(p, 2)) for a, b, p in edges])
ev_te = events(test_home.P, VA, DAYS * 1440)
days = (DAYS * 1440 - VA) / 1440
mf = [a for a in anoms if a.kind == "missing_follower"]
for k in (1, 2):
    al = graphcheck.missing_follower_alarms(ev_te, edges, window_s=900, min_lag_s=60, k_min=k)
    tt = ((al["time"] - t0).dt.total_seconds() / 60).to_numpy() if len(al) else np.array([])
    hit = 0
    for a in mf:
        near = (tt >= a.start - 15) & (tt <= a.start + 5) if len(tt) else np.array([False])
        hit += int(near.any())
    tp_alarm = sum(1 for t in tt if any(a.start - 15 <= t <= a.start + 5 for a in mf))
    print(f"k_min={k}: alarms {len(al)} over {days:.0f} days; missing followers caught {hit}/{len(mf)}; alarms not tied to an injected case {len(al)-tp_alarm} ({(len(al)-tp_alarm)/days:.1f}/day)")
