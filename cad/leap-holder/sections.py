"""Cross-sections of the Leap insert (exact slices of the solid), for checking walls, pocket and tunnel by eye."""
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

sys.path.insert(0, str(Path(__file__).parent))
import leap_insert as li

part, info = li.build()
cuts = [
    ("plan at z=20 (top down, through pocket + tunnel)", part.slice(20.0), "x", "y"),
    ("plan at z=5 (top down, hollow underside)", part.slice(5.0), "x", "y"),
    ("long section at y=mid (side view)", part.rotate([90, 0, 0]).slice(info["W"] / 2), "x", "z"),
    (f"cross-section at x={li.SIDE + 40:.0f} (through the Leap)", part.rotate([0, -90, 0]).slice(li.SIDE + 40), "z->", "y"),
    (f"cross-section at x={li.L - li.SIDE / 2:.0f} (through the plug tunnel)", part.rotate([0, -90, 0]).slice(li.L - li.SIDE / 2), "z->", "y"),
    (f"end view at x={li.L - 1:.0f} (the plug exit in the end wall)", part.rotate([0, -90, 0]).slice(li.L - 1), "z->", "y"),
]
fig, axes = plt.subplots(len(cuts), 1, figsize=(8, 15), dpi=110)
for ax, (title, cs, xl, yl) in zip(axes, cuts):
    for poly in cs.to_polygons():
        ax.add_patch(Polygon(poly, closed=True, facecolor="#8fa3c8", edgecolor="#1b2a4a", lw=0.8))
    ax.autoscale_view(); ax.set_aspect("equal"); ax.set_title(title, fontsize=10)
    ax.grid(True, lw=0.3); ax.set_xlabel(xl); ax.set_ylabel(yl)
fig.tight_layout()
out = li.OUT / "leap_insert_sections.png"
fig.savefig(out)
print(out)
