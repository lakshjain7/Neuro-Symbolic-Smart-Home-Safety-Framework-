"""fig8_trace.png: real PZEM readings (20 s samples) of the charger, mixer and speaker sockets during three timed charger then mixer sessions.
usage: python make_trace_figure.py <dir with pzem1.csv pzem2.csv pzem3.csv actions.csv>"""
import sys, os, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.dates as mdates
D = sys.argv[1]; TZ = "Asia/Kolkata"
def load(k):
    d = pd.read_csv(os.path.join(D, f"pzem{k}.csv")).rename(columns={"field1": "V", "field2": "I", "field3": "P"})
    d["t"] = pd.to_datetime(d["created_at"], utc=True).dt.tz_convert(TZ); return d
c, sp, mx = load(1), load(2), load(3)
a = pd.read_csv(os.path.join(D, "actions.csv")); a["t"] = pd.to_datetime(a["ts"]); a = a[a.kind == "action"]
t0, t1 = pd.Timestamp("2026-12-12 14:47:00", tz=TZ), pd.Timestamp("2026-12-12 14:58:00", tz=TZ)
w = lambda d: d[(d.t >= t0) & (d.t <= t1)]
plt.rcParams.update({"font.size": 14, "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans"})
fig, (ax, bx) = plt.subplots(2, 1, figsize=(9.4, 2.7), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
ax.step(w(c).t, w(c).P, where="post", color="#d9822b", lw=2.2, label="charger, socket 1")
ax.step(w(mx).t, w(mx).P, where="post", color="#1f5fa8", lw=2.2, label="mixer, socket 3")
ax.set_ylabel("W", fontsize=14); ax.legend(frameon=False, loc="lower center", fontsize=13, ncol=2, bbox_to_anchor=(0.5, 1.0))
bx.step(w(sp).t, w(sp).V, where="post", color="#2a8f5b", lw=2.4)
bx.set_ylabel("V", fontsize=14); bx.set_xlabel("time, IST (speaker socket voltage below)")
bx.xaxis.set_major_locator(mdates.MinuteLocator(interval=2, tz=c.t.dt.tz)); bx.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=c.t.dt.tz))
fig.tight_layout(); fig.savefig("fig8_trace.png", dpi=250, facecolor="white")
