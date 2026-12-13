"""Do 'A then B' relations found in AMPds2 year 1 reappear in year 2?  [real, AMPds2]
usage: python demo_ampds_relations.py states.csv.gz devices.csv
Events = OFF->ON transitions of the 5-min ON/OFF states (device codes only; names not used)."""
import sys, numpy as np, pandas as pd
from nsg import relations
st = pd.read_csv(sys.argv[1]); dv = pd.read_csv(sys.argv[2]).set_index("device")
st["time"] = pd.to_datetime(st.unix_ts, unit="s", utc=True)
st = st.set_index("time").drop(columns="unix_ts")
keep = [d for d in st.columns if d != "WHE" and 0.01 < dv.loc[d, "fraction_on"] < 0.9]   # WHE = whole-house meter: it is the sum of the others, so it is excluded; drop never-on / always-on
rows = []
for d in keep:
    x = st[d].values; ch = np.flatnonzero(np.diff(x) != 0) + 1
    for i in ch: rows.append((st.index[i], d, "up" if x[i] > x[i-1] else "down"))
ev = pd.DataFrame(rows, columns=["time", "node", "direction"]); ev["kind"] = "step"
mid = st.index[0] + (st.index[-1] - st.index[0]) / 2
def learn(e, a, b):
    return relations.learn_sequences(e[(e.time >= a) & (e.time < b)], a, b, window_s=7200, min_lag_s=float(sys.argv[3]) if len(sys.argv) > 3 else 300,
                                     min_src=30, n_perm=300, null="jitter", jitter_s=1800, seed=1)
y1 = learn(ev, st.index[0], mid); y1 = y1[(y1.q < 0.05) & (y1.lift >= 1.5)]
y2 = learn(ev, mid, st.index[-1]); y2all = y2.set_index(["src", "dst"])
print("devices used:", keep); print("events:", len(ev), " year-1 relations q<.05, lift>=1.5:", len(y1))
out = []
for r in y1.itertuples():
    k = (r.src, r.dst); r2 = y2all.loc[k] if k in y2all.index else None
    out.append((r.src, r.dst, r.n_src, r.hits, round(r.delay_s / 60), round(r.lift, 2), round(r.q, 4),
                None if r2 is None else round(r2.lift, 2), None if r2 is None else round(r2.q, 4)))
o = pd.DataFrame(out, columns=["A", "B", "n_A", "hits", "delay_min", "lift_y1", "q_y1", "lift_y2", "q_y2"]).sort_values("q_y1")
print(o.head(15).to_string(index=False))
rep = ((o.q_y2 < 0.05) & (o.lift_y2 >= 1.5)).sum()
print(f"\nreplicated in year 2 (q<.05, lift>=1.5): {rep}/{len(o)}")
