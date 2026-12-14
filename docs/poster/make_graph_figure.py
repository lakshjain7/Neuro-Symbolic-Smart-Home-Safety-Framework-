"""fig7_graph.png: learned graph on the testbed. Time edge from the relation learner, space edge from the supply-voltage effect [real, 2026-12-12]."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
fig, ax = plt.subplots(figsize=(6.0, 2.5), dpi=250); ax.set_xlim(0, 10); ax.set_ylim(0, 4.2); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.05, 0.05), 9.9, 4.1, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#f7f7f7", ec="#888", ls=":", lw=1.4))
xs = {"charger": 1.6, "mixer": 5.0, "speaker": 8.4}
lab = {"charger": "charger\nsocket 1", "mixer": "mixer\nsocket 3", "speaker": "speaker\nsocket 2"}
for n, x in xs.items():
    ax.add_patch(FancyBboxPatch((x - 1.2, 1.55), 2.4, 1.0, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#e8effa", ec="#1f5fa8", lw=2.2))
    ax.text(x, 2.05, lab[n], ha="center", va="center", fontsize=13)
ax.add_patch(FancyArrowPatch((xs["charger"] + 0.6, 2.6), (xs["mixer"] - 0.6, 2.6), connectionstyle="arc3,rad=-0.3", arrowstyle="-|>", mutation_scale=20, color="#1f5fa8", lw=3))
ax.text(3.3, 3.75, "time edge: mixer follows charger, median 36.5 s", ha="center", va="center", fontsize=12.5, color="#1f5fa8", weight="bold")
ax.plot([xs["charger"], xs["speaker"]], [1.0, 1.0], color="#c45a00", lw=3, solid_capstyle="round")
for n, x in xs.items():
    ax.plot([x, x], [1.0, 1.55], color="#c45a00", lw=2, ls=(0, (2, 1.3)))
ax.text(5, 0.5, "space edge: shared supply, one breaker", ha="center", va="center", fontsize=12.5, color="#c45a00", weight="bold")
fig.savefig("fig7_graph.png", bbox_inches="tight", facecolor="white")
