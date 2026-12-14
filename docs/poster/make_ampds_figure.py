"""fig6_habits.png: P(device ON | hour of day) in year 1 of AMPds2, device names from the project's own config. usage: python make_ampds_figure.py states.csv.gz"""
import sys, numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
st = pd.read_csv(sys.argv[1]); idx = pd.to_datetime(st.unix_ts, unit="s", utc=True).dt.tz_convert("America/Vancouver")
st = st.drop(columns="unix_ts"); st.index = idx
y1 = st.iloc[: len(st) // 2]
names = {"TVE": "TV", "OFE": "Home office", "B2E": "South bedroom", "FGE": "Fridge"}
fig, axs = plt.subplots(1, 4, figsize=(6.4, 2.1), dpi=300, sharex=True, sharey=True)
for ax, (code, nm) in zip(axs.ravel(), names.items()):
    p = y1[code].groupby(y1.index.hour).mean().reindex(range(24))
    ax.fill_between(p.index, p.values, color="#9ec5e8"); ax.plot(p.index, p.values, color="#1f5fa8", lw=1.6)
    ax.set_title(nm, fontsize=11); ax.set_ylim(0, 1); ax.set_xlim(0, 23); ax.set_xticks([0, 12, 23]); ax.tick_params(labelsize=10); ax.grid(alpha=.3)
for ax in axs: ax.set_xlabel("hour of day", fontsize=10)
axs[0].set_ylabel("fraction ON", fontsize=10)
fig.tight_layout(); fig.savefig("fig6_habits.png", facecolor="white")
