"""fig7_graph.png: learned graph on the testbed. Time edge from the relation learner, space edge from the supply-voltage effect [real, 2026-12-12]."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
fig, ax = plt.subplots(figsize=(9.6, 3.9), dpi=200); ax.set_xlim(0, 10); ax.set_ylim(0, 4.1); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.1, 0.1), 9.8, 3.9, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#f7f7f7", ec="#888", ls=":", lw=1.6))
ax.text(9.7, 3.8, "one zone: one C16 breaker", ha="right", va="center", fontsize=13, color="#555", style="italic")
xs = {"charger": 1.7, "mixer": 5.0, "speaker": 8.3}
lab = {"charger": "charger\n(socket 1)", "mixer": "mixer\n(socket 3)", "speaker": "speaker\n(socket 2)"}
for n, x in xs.items():
    ax.add_patch(FancyBboxPatch((x - 1.0, 1.5), 2.0, 1.0, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#e8effa", ec="#1f5fa8", lw=2.8))
    ax.text(x, 2.0, lab[n], ha="center", va="center", fontsize=16)
ax.add_patch(FancyArrowPatch((xs["charger"] + 0.5, 2.55), (xs["mixer"] - 0.5, 2.55), connectionstyle="arc3,rad=-0.35", arrowstyle="-|>", mutation_scale=26, color="#1f5fa8", lw=4))
ax.text(3.35, 3.5, "time edge: mixer on follows charger on\nmedian 36.5 s, 6 of 10 times", ha="center", va="center", fontsize=14, color="#1f5fa8", weight="bold")
ax.plot([xs["charger"], xs["speaker"]], [0.95, 0.95], color="#c45a00", lw=4, solid_capstyle="round")
for n, x in xs.items():
    ax.plot([x, x], [0.95, 1.5], color="#c45a00", lw=2.5, ls=(0, (2, 1.3)))
ax.text(5, 0.45, "space edge: shared supply line. When the mixer switches off, voltage\non the charger socket rises 0.8 V and on the speaker socket 1.0 V", ha="center", va="center", fontsize=14, color="#c45a00", weight="bold")
fig.savefig("fig7_graph.png", bbox_inches="tight", facecolor="white")
