"""[synthetic benchmark] Graph transformer vs ablations vs a plain z-score on a larger synthetic home.
usage: python demo_graph_transformer.py [model_seed] [epochs]"""
import sys, time
import numpy as np, pandas as pd, torch
from nsg import synth_home as sh, gtransformer as gt, relations

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
EPOCHS = int(sys.argv[2]) if len(sys.argv) > 2 else 6
torch.set_num_threads(4)
DAYS, TR, VA = 26, 16 * 1440, 19 * 1440
W = 10
home = sh.simulate(DAYS, seed=11)
test_home, anoms = sh.inject(home, VA, DAYS * 1440, per_kind=12, seed=5)
print(f"synthetic home: {sh.N} devices, 2 circuits, {DAYS} days at 1 min = {DAYS*1440} steps; train {TR//1440} d, val {(VA-TR)//1440} d, test {DAYS-VA//1440} d")
print(f"injected anomalies in test: {len(anoms)} ({pd.Series([a.kind for a in anoms]).value_counts().to_dict()})")

# ---- Step 2 of the method: learn the graph from training events (the same relation learner as on real data)
t0 = pd.Timestamp("2026-01-01", tz="UTC")
rows = []
for d in range(sh.N):
    x = home.on[:TR, d].astype(int); ch = np.flatnonzero(np.diff(x) != 0) + 1
    rows += [(t0 + pd.Timedelta(minutes=int(i)), f"n{d}", "up" if x[i] > x[i - 1] else "down", "step") for i in ch]
ev = pd.DataFrame(rows, columns=["time", "node", "direction", "kind"])
ed = relations.learn_sequences(ev, t0, t0 + pd.Timedelta(minutes=TR), window_s=900, min_lag_s=60, min_src=20, n_perm=600, null="jitter", jitter_s=600, seed=1)
ed = ed[(ed.q < 0.05) & (ed.lift >= 1.5) & (ed.src.str.endswith(":up")) & (ed.dst.str.endswith(":up"))]
learned = {(int(r.src.split(":")[0][1:]), int(r.dst.split(":")[0][1:])) for r in ed.itertuples()}
print("learned on-on edges:", sorted((sh.NAMES[a], sh.NAMES[b]) for a, b in learned))
print("planted:", sorted((sh.NAMES[a], sh.NAMES[b]) for a, b, *_ in sh.RELATIONS))
allow = np.eye(sh.N, dtype=bool) | (sh.ZONE[:, None] == sh.ZONE[None])           # symbolic: same circuit
for a, b in learned:
    allow[a, b] = allow[b, a] = True
block_graph, block_dense = ~allow, np.zeros((sh.N, sh.N), bool)
print(f"edges allowed: {int(allow.sum()) - sh.N} of {sh.N*(sh.N-1)} possible directed pairs (same-circuit + learned)")

F_train, stats = gt.features(home.P, home.V, home.I)
F_test, _ = gt.features(test_home.P, test_home.V, test_home.I, stats)
hour = home.hour.astype(np.float32)
va_idx = np.arange(TR + W, VA); te_idx = np.arange(VA + W, DAYS * 1440)

def calibrate_and_eval(name, S_val, S_te, norm="mad"):
    med = np.median(S_val, 0)
    sc = (1.4826 * np.median(np.abs(S_val - med), 0) + 0.05) if norm == "mad" else (np.percentile(S_val, 99.5, 0) - med + 0.05)
    comb = lambda S: ((S - med) / sc).max(-1)                      # [steps, N]
    cv, ct = comb(S_val), comb(S_te)
    sv, st = cv.max(1), ct.max(1)
    def runs(series, ok, thr):
        a = (series > thr) & ok; n, last = 0, -99
        for i in np.flatnonzero(a):
            if i - last > 5: n += 1
            last = i
        return n
    ok_v = np.ones(len(sv), bool); days_v = len(sv) / 1440
    thr = None
    for q in np.linspace(99.99, 80, 400):
        t_ = np.percentile(sv, q)
        if runs(sv, ok_v, t_) / days_v >= 2.0: thr = t_; break
    thr = thr if thr is not None else np.percentile(sv, 80)
    clean = np.ones(len(st), bool)
    for a in anoms:
        clean[max(0, a.start - VA - W - 15): a.start - VA - W + a.length + 15] = False
    fa = runs(st, clean, thr) / (clean.sum() / 1440)
    res = {}
    for a in anoms:
        lo = a.start - (VA + W); seg = slice(max(lo, 0), lo + a.length + 3)
        hit = st[seg].max() > thr
        node_ok = False
        if hit:
            k = int(np.argmax(st[seg])); node_ok = int(np.argmax(ct[seg][k])) == a.node
        r = res.setdefault(a.kind, [0, 0, 0]); r[0] += 1; r[1] += hit; r[2] += node_ok
    tot = np.array(list(res.values())).sum(0)
    print(f"{name:<28} [{norm}] false alarms/day {fa:4.1f} | detected {tot[1]}/{tot[0]} ({tot[1]/tot[0]:.0%}) | right device {tot[2]}/{tot[0]} ({tot[2]/tot[0]:.0%}) | " +
          " ".join(f"{k[:6]} {v[1]}/{v[0]}" for k, v in res.items()), flush=True)
    return res

# ---- baseline: hour-blind z-score per device and reading
mu, sd = F_train[:TR].mean(0), F_train[:TR].std(0) + 1e-3
zs = lambda F, idx: np.repeat(np.abs((F[idx] - mu) / sd).max(-1)[..., None], 4, -1)
print("\n=== results (same alarm budget: 2 false alarms/day, calibrated on clean validation) ===")
calibrate_and_eval("z-score (no context)", zs(F_train, va_idx), zs(F_test, te_idx))

variants = [("graph transformer (full)", dict(block=block_graph, spatial=True, use_hour=True)),
            ("  - no spatial attention", dict(block=block_graph, spatial=False, use_hour=True)),
            ("  - no graph (dense attention)", dict(block=block_dense, spatial=True, use_hour=True)),
            ("  - no hour of day", dict(block=block_graph, spatial=True, use_hour=False))]
for name, cfg in variants:
    t = time.time()
    m = gt.train(F_train, hour, cfg["block"], 0, TR, window=W, epochs=EPOCHS, seed=seed, spatial=cfg["spatial"], use_hour=cfg["use_hour"])
    Sv = gt.score(m, F_train, hour, va_idx, W); St = gt.score(m, F_test, hour, te_idx, W)
    np.savez_compressed(f"/tmp/claude-0/s/902327728314/scratchpad/scores_{name.strip().replace(' ','_')}.npz", Sv=Sv, St=St)
    calibrate_and_eval(name, Sv, St, "mad"); calibrate_and_eval(name, Sv, St, "q995")
    print(f"   ({time.time()-t:.0f} s)", flush=True)
