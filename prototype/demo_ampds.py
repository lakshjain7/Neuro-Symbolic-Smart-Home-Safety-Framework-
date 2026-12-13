"""Hour-aware surprise on AMPds2 (pre-registered plan in docs/DECISION_LOG.md section 6).
Run: python prototype/demo_ampds.py <ampds_states_5min.csv.gz> <ampds_devices.csv>"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from nsg import context as cx
S = pd.read_csv(sys.argv[1]); dev = pd.read_csv(sys.argv[2])
ts = pd.to_datetime(S.unix_ts, unit="s", utc=True).dt.tz_convert("America/Vancouver")
S.index = ts
ZONES = ["B2E", "TVE", "OFE", "FGE"]
hour = (ts.dt.hour + ts.dt.minute / 60).to_numpy()
X = S[ZONES]; ok = X.notna().all(axis=1).to_numpy(); X = X.fillna(0).astype(int).to_numpy()
t0 = ts.iloc[0]; split = t0 + pd.DateOffset(months=12); val0 = t0 + pd.DateOffset(months=9)
tr = (ts < split).to_numpy() & ok; te = (ts >= split).to_numpy() & ok
va = (ts >= val0).to_numpy() & (ts < split).to_numpy() & ok; tr_in = (ts < val0).to_numpy() & ok
day = ts.dt.date.to_numpy()
print(f"data {ts.iloc[0]:%Y-%m-%d} .. {ts.iloc[-1]:%Y-%m-%d}; train {tr.sum()} samples, test {te.sum()} samples; missing rows {(~ok).sum()}")
print("\nDevice classes from signature (median ON watts, power factor):")
cls = {r.device: cx.device_class(r.median_on_w, r.median_on_pf) for r in dev.itertuples()}
print(pd.DataFrame({"device": dev.device, "median_on_w": dev.median_on_w, "pf": dev.median_on_pf, "class": [cls[d] for d in dev.device], "fraction_on": dev.fraction_on}).to_string(index=False))

def ll(m, mask): return -m.surprise(hour[mask], X[mask])
class Hard(cx.ContextModel):
    def __init__(s, n): super().__init__(n, bandwidth_h=1e-3, alpha=0.5, n_bins=2)
    def _bin(s, h): h = np.asarray(h) % 24; return ((h >= 6) & (h < 22)).astype(int)
print("\nBandwidth chosen inside the training year (validation = last 3 training months):")
best, bestll = None, -1e9
for bw in (0.25, 0.5, 1, 2, 3, 4, 6):
    m = cx.ContextModel(4, bandwidth_h=bw).fit(hour[tr_in], X[tr_in]); v = ll(m, va).mean(); print(f"  bw={bw:<5} validation log-lik {v:.4f}")
    if v > bestll: best, bestll = bw, v
print("chosen bandwidth:", best, "h")
models = {"context-free": cx.GlobalModel(4).fit(hour[tr], X[tr]), "hard bins 06-22": Hard(4).fit(hour[tr], X[tr]), f"kernel {best} h": cx.ContextModel(4, bandwidth_h=best).fit(hour[tr], X[tr])}
rng = np.random.default_rng(0)
days = np.unique(day[te]); dayidx = {d: np.where(day[te] == d)[0] for d in days}
L = {k: ll(m, te) for k, m in models.items()}
def boot(v, ref=None, n=2000):
    per = np.array([(v - (0 if ref is None else ref))[dayidx[d]].mean() for d in days]); bs = [per[rng.integers(0, len(per), len(per))].mean() for _ in range(n)]
    return per.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)
print("\nMETRIC 1  held-out log-likelihood per 5-min sample, test year (higher = better), 95% interval over days")
for k, v in L.items(): m_, lo, hi = boot(v); print(f"  {k:<18} {m_:8.4f}  [{lo:.4f}, {hi:.4f}]")
ck, hk, kk = list(L)
for a, b in ((hk, ck), (kk, ck), (kk, hk)):
    m_, lo, hi = boot(L[a], L[b]); print(f"  difference {a} - {b}: {m_:+.4f}  [{lo:+.4f}, {hi:+.4f}]")

# METRIC 2: anomaly AUC
Xa = X.copy(); lab = np.zeros(len(X), bool); r = np.random.default_rng(1)
for d in days:
    idx = np.where((day == d) & te & (hour >= 1) & (hour < 4.5))[0]
    if len(idx) < 8: continue
    st = idx[r.integers(0, len(idx) - 6)]; Xa[st:st+6, [ZONES.index("TVE"), ZONES.index("OFE"), ZONES.index("B2E")]] = 1; lab[st:st+6] = True
def auc(a, n): n = np.sort(n); return np.mean((np.searchsorted(n, a, "left") + np.searchsorted(n, a, "right")) / 2 / len(n))
print(f"\nMETRIC 2  anomaly AUC: TV+office+bedroom all ON for 30 min at 01:00-04:30, one per test day ({lab.sum()//6} injected)")
for k, m in models.items():
    sc = m.surprise(hour, Xa); a = auc(sc[lab], sc[te & ~lab]); 
    bsa = []
    for _ in range(300):
        pick = rng.choice(days, len(days)); mm = np.isin(day, pick) & te
        bsa.append(auc(sc[lab & mm], sc[mm & ~lab]) if (lab & mm).any() else np.nan)
    print(f"  {k:<18} AUC {a:.3f}  [{np.nanpercentile(bsa,2.5):.3f}, {np.nanpercentile(bsa,97.5):.3f}]")

# habit profile figure
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 15, "axes.spines.top": False, "axes.spines.right": False})
show = ["B2E", "TVE", "OFE", "FGE", "FRE", "WHE"]; hb = np.floor(hour).astype(int)
prof = np.array([[S[d].to_numpy()[tr & (hb == h)].mean() if d in S else np.nan for h in range(24)] for d in show])
fig, ax = plt.subplots(figsize=(9.6, 3.4)); im = ax.imshow(prof, aspect="auto", cmap="Blues", vmin=0, vmax=1, extent=[0, 24, len(show), 0])
ax.set_yticks(np.arange(len(show)) + .5); ax.set_yticklabels([f"{d} ({cls[d]})" for d in show], fontsize=12); ax.set_xticks([0, 6, 12, 18, 24]); ax.set_xlabel("Hour of day (Vancouver time)")
cb = fig.colorbar(im, ax=ax, pad=0.01); cb.set_label("P(ON | hour)", fontsize=12)
fig.savefig(os.path.join(os.path.dirname(__file__), "..", "docs", "poster", "fig6_habits.png"), dpi=200, bbox_inches="tight")
print("\nper-device habit (P ON by hour, training year):"); print(pd.DataFrame(prof, index=show, columns=range(24)).iloc[:, [0, 3, 6, 9, 12, 15, 18, 21]].round(2).to_string())
