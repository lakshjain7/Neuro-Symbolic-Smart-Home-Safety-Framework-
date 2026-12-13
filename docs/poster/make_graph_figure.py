"""fig7_graph.png: the learned graph on the real board. Temporal edges from the relation learner, spatial edges from the voltage effect [real, 2026-12-12]."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
fig, ax = plt.subplots(figsize=(9.6, 4.3), dpi=200); ax.set_xlim(0, 10); ax.set_ylim(0, 4.5); ax.axis("off")
ax.add_patch(FancyBboxPatch((0.15, 0.2), 9.7, 4.0, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#f7f7f7", ec="#888", ls=":", lw=1.5))
ax.text(5, 4.0, "one zone: 3-socket board on one breaker (shared supply)", ha="center", va="center", fontsize=12, color="#555", style="italic")
pos = {"charger\n(plug 1)": (1.6, 2.1), "mixer\n(plug 3)": (5.0, 2.1), "speaker\n(plug 2)": (8.4, 2.1)}
for n, (x, y) in pos.items():
    ax.add_patch(FancyBboxPatch((x - 0.95, y - 0.5), 1.9, 1.0, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#e8effa", ec="#1f5fa8", lw=2.5))
    ax.text(x, y, n, ha="center", va="center", fontsize=14)
def arr(a, b, rad, color, ls, lw, label, lx, ly, bold=False):
    ax.add_patch(FancyArrowPatch(a, b, connectionstyle=f"arc3,rad={rad}", arrowstyle="-|>", mutation_scale=22, color=color, ls=ls, lw=lw))
    ax.text(lx, ly, label, ha="center", va="center", fontsize=11.5, color=color, weight="bold" if bold else "normal")
arr((2.55, 2.45), (4.05, 2.45), -0.45, "#1f5fa8", "-", 3.5, "TIME edge: mixer on follows\ncharger on, 36.5 s later", 3.3, 3.45, True)
arr((4.05, 1.85), (2.55, 1.85), -0.45, "#777", "--", 1.8, "time edge from our\nscripted pauses", 3.3, 0.85)
arr((5.95, 2.45), (7.45, 2.45), -0.45, "#777", "--", 1.8, "time edge from our\nscripted pauses (58 s)", 6.7, 3.45)
ax.annotate("", xy=(2.2, 1.55), xytext=(4.4, 1.55), arrowprops=dict(arrowstyle="<->", color="#d2691e", lw=0, alpha=0))
ax.text(6.7, 0.85, "SPACE edge: when the mixer switches off,\nvoltage on the other plugs rises\n+0.8 V (charger), +1.0 V (speaker)", ha="center", va="center", fontsize=11.5, color="#c45a00", weight="bold")
for tx in (1.6, 8.4):
    ax.add_patch(FancyArrowPatch((5.0, 1.55), (tx, 1.55), connectionstyle="arc3,rad=0", arrowstyle="-|>", mutation_scale=1, color="none"))
ax.add_patch(FancyArrowPatch((4.6, 1.6), (1.9, 1.6), arrowstyle="-|>", mutation_scale=18, color="#c45a00", lw=2.5, ls=(0, (1, 1.2)), connectionstyle="arc3,rad=0.0"))
ax.add_patch(FancyArrowPatch((5.4, 1.6), (8.1, 1.6), arrowstyle="-|>", mutation_scale=18, color="#c45a00", lw=2.5, ls=(0, (1, 1.2)), connectionstyle="arc3,rad=0.0"))
fig.savefig("fig7_graph.png", bbox_inches="tight", facecolor="white")
