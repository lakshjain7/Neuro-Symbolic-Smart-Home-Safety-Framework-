"""Graph transformer on real AMPds2 ON/OFF states: learn on year 1, test on year 2.  [real, AMPds2]
usage: python demo_ampds_transformer.py states.csv.gz devices.csv
Task: hide the newest state of random devices and predict P(ON). Reported: mean log likelihood (nats, higher is better)
over all hidden device slots and over the slots where the state really changed. Baselines use the same hidden slots."""
import sys, time, numpy as np, pandas as pd
from nsg import relations, state_transformer as stf
st = pd.read_csv(sys.argv[1]); dv = pd.read_csv(sys.argv[2]).set_index("device")
ts = pd.to_datetime(st.unix_ts, unit="s", utc=True).dt.tz_convert("America/Vancouver")
keep = [d for d in st.columns if d not in ("unix_ts", "WHE") and 0.01 < dv.loc[d, "fraction_on"] < 0.9]
X = st[keep].values.astype(np.float32); hour = (ts.dt.hour + ts.dt.minute / 60).values.astype(np.float32); T, N = X.shape; mid = T // 2; W = 12
print("devices", keep, "steps", T)
# edges learned on year 1 (same call as the relation demo)
idx_t = pd.DatetimeIndex(ts.dt.tz_convert("UTC")); rows = []
for j, d in enumerate(keep):
    ch = np.flatnonzero(np.diff(X[:, j]) != 0) + 1
    rows += [(idx_t[i], d, "up" if X[i, j] > X[i - 1, j] else "down") for i in ch if i < mid]
ev = pd.DataFrame(rows, columns=["time", "node", "direction"]); ev["kind"] = "step"
e1 = relations.learn_sequences(ev, idx_t[0], idx_t[mid], window_s=7200, min_lag_s=300, min_src=30, n_perm=300, null="jitter", jitter_s=1800, seed=1)
e1 = e1[(e1.q < 0.05) & (e1.lift >= 1.5)]
A = np.eye(N, dtype=bool); pos = {d: i for i, d in enumerate(keep)}
for r in e1.itertuples():
    a, b = pos[r.src.split(":")[0] if ":" in str(r.src) else r.src], pos[r.dst.split(":")[0] if ":" in str(r.dst) else r.dst]; A[a, b] = A[b, a] = True
print("learned edges year 1:", len(e1), " device pairs connected:", int((A.sum() - N) / 2), "of", N * (N - 1) // 2)
# held out slots (year 2), same for every method
rng = np.random.default_rng(7); te = np.arange(mid + W, T - 1)
hide = rng.random((len(te), N)) < 0.25; hide[~hide.any(1), 0] = True
y = X[te]; prev = X[te - 1]; changed = (y != prev)
def ll(p, y_):
    p = np.clip(p, 1e-4, 1 - 1e-4); return y_ * np.log(p) + (1 - y_) * np.log(1 - p)
def report(name, P):
    l = ll(P, y); a = l[hide].mean(); c = l[hide & changed].mean()
    print(f"{name:34s} all slots {a:8.4f}   slots that changed {c:8.3f}   (n changed {int((hide & changed).sum())})", flush=True); return a, c
# baselines learned on year 1
Y1 = X[W:mid]; H1 = hour[W:mid]; P1 = X[W - 1:mid - 1]
bins = np.arange(48); hb = lambda h: (h * 2).astype(int) % 48
def kern(hv, s=1.0):                                  # circular Gaussian weights between hour bins (sigma 0.5 h = 1 bin)
    d = np.abs(bins[:, None] - bins[None]); d = np.minimum(d, 48 - d); K = np.exp(-d ** 2 / (2 * s ** 2)); return K / K.sum(1, keepdims=True)
K = kern(None)
cnt_on = np.zeros((48, N)); cnt = np.zeros((48, N))
for b in range(48):
    m_ = hb(H1) == b; cnt_on[b] = Y1[m_].sum(0); cnt[b] = m_.sum()
Ph = (K @ cnt_on + .5) / (K @ cnt + 1.0)                         # P(on | hour), per device
report("hour only (kernel)", Ph[hb(hour[te])])
Pp = np.zeros((2, N))
for s in (0, 1): Pp[s] = ((Y1 * (P1 == s)).sum(0) + .5) / ((P1 == s).sum(0) + 1.0)
report("own previous state", Pp[prev.astype(int), np.arange(N)[None]])
cnt_on2 = np.zeros((2, 48, N)); cnt2 = np.zeros((2, 48, N))
for s in (0, 1):
    for b in range(48):
        m_ = (hb(H1) == b)[:, None] & (P1 == s); cnt_on2[s, b] = (Y1 * m_).sum(0); cnt2[s, b] = m_.sum(0)
Pph = np.stack([(K @ cnt_on2[s] + .5) / (K @ cnt2[s] + 1.0) for s in (0, 1)])
report("own previous state and hour", Pph[prev.astype(int), hb(hour[te])[:, None], np.arange(N)[None]])
res = {}
for name, kw, eb in (("transformer, own history only", dict(spatial=False), None),
                     ("transformer, learned edges", dict(spatial=True), ~A),
                     ("transformer, all devices", dict(spatial=True), None)):
    t0 = time.time(); print(name, flush=True)
    m = stf.train(X, hour, 0, mid, eb, window=W, epochs=3, **kw)
    P = stf.predict(m, X, hour, te, hide, window=W); res[name] = report(name, P); print(f"  ({time.time() - t0:.0f} s)")
