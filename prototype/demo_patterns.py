"""Show the algorithm finding patterns. Run: python prototype/demo_patterns.py <dir with pzem1/2/3.csv exports>"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from nsg import ingest, events, relations, compose, context as cx
from nsg.compose import Relation
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 20)
TZ = "Asia/Kolkata"; NAME = {"pzem1": "charger", "pzem2": "speaker", "pzem3": "mixer"}
def show(e, cols):
    e = e.copy()
    for k in ("src", "dst"): e[k] = e[k].map(lambda s: f"{NAME.get(s.split(':')[0], s.split(':')[0])}:{s.split(':')[1]}")
    return e[cols].round(3).to_string(index=False)

print("="*78, "\nA. REAL session (your board, 13:10-15:20 IST): events -> relations, signals only\n" + "="*78)
D = sys.argv[1]
F = dict(field1="voltage", field2="current", field3="active_power", field4="apparent_power", field5="reactive_power", field6="power_factor", field7="frequency", field8="energy")
T0, T1 = pd.Timestamp("2026-12-12 13:10", tz=TZ), pd.Timestamp("2026-12-12 15:20", tz=TZ)
parts = []
for i in (1, 2, 3):
    r = pd.read_csv(os.path.join(D, f"pzem{i}.csv")).rename(columns=F); r["time"] = pd.to_datetime(r["created_at"], utc=True).dt.tz_convert(TZ)
    e = events.detect_all(ingest.load_channel(r, f"pzem{i}").loc[T0:T1], f"pzem{i}", k=3.0); e = e[e.kind == "step"].reset_index(drop=True)
    parts.append(events.merge_bursts(e, max_off_s=45.0) if i != 2 else e)
E = events.concat_events(parts); E["time"] = pd.to_datetime(E["time"], utc=True).dt.tz_convert(TZ)
print("events found per plug and direction:"); print(E.groupby(["node", "direction"]).size().unstack().rename(index=NAME).to_string())
seq = relations.learn_sequences(E, T0, T1, window_s=300, min_lag_s=15, n_perm=2000, seed=31, null="jitter", jitter_s=150)
seq = seq[seq.n_src >= 4].sort_values("p")
print("\nSEQUENCE candidates (A then B within 300 s), jitter null, n_perm=2000; lowest p first:")
print(show(seq.head(8), ["src", "dst", "n_src", "hits", "prob", "chance", "lift", "delay_s", "p", "q"]))
print("\nkept as relations (q < 0.05, lift >= 1.5, hits >= 4):")
k = seq[(seq.q < 0.05) & (seq.lift >= 1.5) & (seq.hits >= 4)]
print(show(k, ["src", "dst", "n_src", "hits", "delay_s", "p", "q"]) if len(k) else "  none")

print("\n" + "="*78, "\nB. COMPOSED 24 h recording with a PLANTED relation: does it find the planted one?\n" + "="*78)
DEV = ["charger_a", "charger_b", "speaker"]
PL = Relation("sequence", "charger_a", "speaker", delay_s=120.0, jitter_s=15.0, prob=0.85)
rec = []
for sd in range(5):
    _, fr, truth = compose.compose(DEV, [PL], hours=24, seed=sd, bg_per_hour=2.0)
    ch = {n: ingest.load_channel(d, n) for n, d in fr.items()}
    ev = events.concat_events([events.detect_events(d, n) for n, d in ch.items()])
    t0, t1 = min(d.index.min() for d in ch.values()), max(d.index.max() for d in ch.values())
    ed = relations.learn_relations(ev, t0, t1, seed=1, null="jitter"); ed = ed[ed.kind == "sequence"]
    hit = ed[(ed.src == "pzem1:on") & (ed.dst == "pzem3:on")]
    rec.append({"seed": sd, "planted": "charger_a:on -> speaker:on, 120 s +/-15, p=.85", "found_edges": len(ed),
                "planted_found": bool(len(hit)), "delay_s": float(hit.delay_s.iloc[0]) if len(hit) else np.nan,
                "p": float(hit.p.iloc[0]) if len(hit) else np.nan, "q": float(hit.q.iloc[0]) if len(hit) else np.nan,
                "false_edges": len(ed) - len(hit)})
R = pd.DataFrame(rec); print(R.drop(columns="planted").round(4).to_string(index=False))
print(f"planted relation found in {R.planted_found.sum()}/5 recordings; mean delay {R.delay_s.mean():.0f} s (true 120); false sequence edges: {R.false_edges.sum()}")

print("\n" + "="*78, "\nC. TIME CONTEXT (simulated household): learned P(combination | hour) and flagged anomalies\n" + "="*78)
h, s = cx.simulate_household(28, seed=7); m = cx.ContextModel(3, bandwidth_h=1.0).fit(h, s)
names = ["none", "light", "fan", "light+fan", "charger", "light+chg", "fan+chg", "all3"]
tab = pd.DataFrame({"combination": names, "P at 03:00": [m.prob([3.0], np.array([[c & 1, (c >> 1) & 1, (c >> 2) & 1]]))[0] for c in range(8)],
                    "P at 14:00": [m.prob([14.0], np.array([[c & 1, (c >> 1) & 1, (c >> 2) & 1]]))[0] for c in range(8)]})
tab["surprise 03:00"] = -np.log(tab["P at 03:00"]); tab["surprise 14:00"] = -np.log(tab["P at 14:00"]); print(tab.round(3).to_string(index=False))
print("\nanomaly = light+fan injected for 30 min between 01:00 and 05:00 (6 windows per 14 test days); 10 seeds; threshold = 99th percentile of training surprise")
print("alarm needs min_run consecutive samples above threshold:")
print("min_run  detected  flagged samples/day outside windows")
for mr in (3, 4, 6):
    D, FA = [], []
    for sd in range(10):
        h, s = cx.simulate_household(28, seed=sd); th, ts = cx.simulate_household(14, seed=1000 + sd); ts = ts.copy(); lab = np.zeros(len(th), bool)
        r = np.random.default_rng(sd)
        for st in r.choice(np.where((th >= 1) & (th < 4))[0][:-8], 6, replace=False): ts[st:st+6, 0] = 1; ts[st:st+6, 1] = 1; lab[st:st+6] = True
        mm = cx.ContextModel(3, bandwidth_h=1.0).fit(h, s); mm.calibrate(h, s, 0.99); f = mm.flag(th, ts, min_run=mr)
        idx = np.where(np.diff(np.r_[0, lab.astype(int), 0]) != 0)[0].reshape(-1, 2)
        D.append(np.mean([f[a:b].any() for a, b in idx])); FA.append(f[~lab].sum() / 14)
    print(f"{mr:>7}  {np.mean(D):8.2f}  {np.mean(FA):8.1f}")
