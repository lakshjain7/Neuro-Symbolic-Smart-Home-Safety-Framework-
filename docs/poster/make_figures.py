"""Poster figures. Real-data figures read the CSV exports from Drive (path in D). Run from repo root: python docs/poster/make_figures.py"""
import sys, os, pickle
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "prototype"))
from nsg import context as cx
D = "/tmp/claude-0/s/902327728314/scratchpad/data12/"
OUT = os.path.dirname(__file__)
plt.rcParams.update({"font.size": 17, "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans"})
BLUE, ORG, GRN, RED, GREY = "#1f5fa8", "#d9822b", "#2a8f5b", "#c0392b", "#6b6b6b"

# ---- Fig 1: pipeline
fig, ax = plt.subplots(figsize=(9.6, 3.0)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 4)
boxes = [("3 meters\nV I P S pf", 0.1), ("Clean +\nalign", 2.1), ("Fault\ndetectors", 4.1), ("Events &\nstates", 6.1), ("Relations\n+ context", 8.1)]
for t, x in boxes:
    ax.add_patch(FancyBboxPatch((x, 1.6), 1.7, 1.5, boxstyle="round,pad=0.05", fc="#eaf1fb", ec=BLUE, lw=2)); ax.text(x + .85, 2.35, t, ha="center", va="center", fontsize=15)
for i in range(4): ax.annotate("", (boxes[i + 1][1] - .02, 2.35), (boxes[i][1] + 1.72, 2.35), arrowprops=dict(arrowstyle="->", lw=2.2, color=GREY))
ax.text(4.95, 0.75, "Output: alarm  +  cause (process change / instrument fault / data-path) or \"undetermined\"", ha="center", fontsize=15, color=RED)
fig.savefig(f"{OUT}/fig1_pipeline.png", dpi=200, bbox_inches="tight"); plt.close(fig)

# ---- Fig 2: real mixer trace with log ticks
F = dict(field1="V", field2="I", field3="P")
d = pd.read_csv(D + "pzem3.csv").rename(columns=F); d["t"] = pd.to_datetime(d["created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
a = pd.read_csv(D + "actions.csv"); a["t"] = pd.to_datetime(a["ts"]); act = a[(a.kind == "action") & (a.device == "mixer")]
t0, t1 = pd.Timestamp("2026-12-12 13:23:00", tz="Asia/Kolkata"), pd.Timestamp("2026-12-12 13:27:30", tz="Asia/Kolkata")
w = d[(d.t >= t0) & (d.t <= t1)]
fig, ax = plt.subplots(figsize=(9.6, 2.6))
ax.step(w.t, w.P, where="post", color=BLUE, lw=2.2, label="measured power (20 s samples)")
for _, r in act[(act.t >= t0) & (act.t <= t1)].iterrows():
    on = str(r.action).lower().startswith("on"); ax.axvline(r.t, color=GRN if on else RED, lw=1.8, ls="--", alpha=.85)
ax.plot([], [], color=GRN, ls="--", label="logged ON"); ax.plot([], [], color=RED, ls="--", label="logged OFF")
ax.set_ylabel("Power, W"); ax.set_xlabel("Time, IST"); ax.legend(frameon=False, fontsize=14, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=3)
import matplotlib.dates as mdates; ax.xaxis.set_major_locator(mdates.MinuteLocator(interval=1, tz=w.t.dt.tz)); ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M', tz=w.t.dt.tz)); fig.savefig(f"{OUT}/fig2_mixer_trace.png", dpi=200, bbox_inches="tight"); plt.close(fig)

# ---- Fig 3: event detection with Wilson CI
def wil(k, n, z=1.96):
    p = k / n; dd = 1 + z * z / n; c = (p + z * z / (2 * n)) / dd; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / dd; return p, c - h, c + h
rows = [("All plugs", 63, 78), ("Charger", 17, 18), ("Mixer", 33, 38), ("Speaker", 15, 22)]
fig, ax = plt.subplots(figsize=(9.6, 3.2))
for i, (nme, k, n) in enumerate(rows):
    p, lo, hi = wil(k, n); ax.barh(i, p, color=BLUE if i == 0 else "#7fa8d6"); ax.errorbar(p, i, xerr=[[p - lo], [hi - p]], color="k", capsize=5, lw=2)
    ax.text(1.02, i, f"{k}/{n}", va="center", fontsize=16)
ax.set_yticks(range(4)); ax.set_yticklabels([r[0] for r in rows]); ax.invert_yaxis(); ax.set_xlim(0, 1.18); ax.set_xticks([0, .25, .5, .75, 1])
ax.set_xlabel("Fraction of logged actions found (95% interval)"); fig.savefig(f"{OUT}/fig3_event_detection.png", dpi=200, bbox_inches="tight"); plt.close(fig)

# ---- Fig 4: time context (simulated household)
h, s = cx.simulate_household(28, seed=7); m = cx.ContextModel(3, bandwidth_h=1.0).fit(h, s)
names = ["none", "light", "fan", "light+fan", "charger", "light+chg", "fan+chg", "all"]
hrs = np.arange(0, 24, 0.5); P = np.array([[m.prob([x], np.array([[c & 1, (c >> 1) & 1, (c >> 2) & 1]]))[0] for x in hrs] for c in range(8)])
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.9), gridspec_kw={"width_ratios": [1.5, 1]})
im = a1.imshow(P, aspect="auto", origin="lower", extent=[0, 24, -.5, 7.5], cmap="Blues"); a1.set_yticks(range(8)); a1.set_yticklabels(names, fontsize=12)
a1.set_xlabel("Hour of day"); a1.set_xticks([0, 6, 12, 18, 24]); a1.set_title("P(combination | hour)", fontsize=15)
c = np.array([[1, 1, 0]]); S = [float(m.surprise([x], c)[0]) for x in hrs]
a2.plot(hrs, S, color=RED, lw=2.5); a2.set_xlabel("Hour of day"); a2.set_ylabel("Surprise, nats"); a2.set_title("light + fan", fontsize=15); a2.set_xticks([0, 6, 12, 18, 24])
fig.tight_layout(); fig.savefig(f"{OUT}/fig4_context.png", dpi=200, bbox_inches="tight"); plt.close(fig)
print("ok", [f for f in os.listdir(OUT) if f.endswith(".png")])
