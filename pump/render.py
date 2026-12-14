"""Render pump/out/*.png views of the assembly (matplotlib, flat shading). Also a watertight check
of each exported 3MF mesh.   uv run python pump/render.py"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from build123d import Mesher
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

sys.path.insert(0, str(Path(__file__).parent))
import syringe_driver as sd

OUT = sd.OUT


def mesh(shape, tol=0.08):
    v, t = shape.tessellate(tol, 0.3)
    return np.array([(p.X, p.Y, p.Z) for p in v]), np.array(t)


def draw(ax, shape, color, alpha=1.0):
    v, t = mesh(shape)
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    shade = 0.45 + 0.55 * np.clip(n @ np.array([0.35, -0.45, 0.82]), 0, 1)
    col = np.clip(np.outer(shade, matplotlib.colors.to_rgb(color)), 0, 1)
    ax.add_collection3d(Poly3DCollection(tri, facecolors=np.c_[col, np.full(len(col), alpha)], edgecolors="none"))
    return v


def view(name, items, elev, azim, title):
    fig = plt.figure(figsize=(11, 7.5), dpi=130)
    ax = fig.add_subplot(111, projection="3d", computed_zorder=False)
    allv = np.vstack([draw(ax, s, c, a) for s, c, a in items])
    lo, hi = allv.min(0), allv.max(0)
    c, r = (lo + hi) / 2, (hi - lo).max() / 2 * 0.58
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev, azim); ax.set_axis_off()
    ax.set_title(title, fontsize=11)
    fig.subplots_adjust(0, 0, 1, 0.95)
    fig.savefig(OUT / name); plt.close(fig)


def main():
    p = sd.P()
    fr, co = sd.frame(p), sd.coupler(p)
    for n in ("frame", "pusher", "coupler"):
        shapes = Mesher().read(str(OUT / f"{n}.3mf"))
        v, t = mesh(shapes[0], 0.05)
        m = trimesh.Trimesh(v, t, process=True)
        print(f"{n}.3mf mesh: watertight={m.is_watertight}, bodies={m.body_count}, volume={m.volume / 1000:.2f} cm3")
    P_, G, B, O, S, R = "#e8e4da", "#3d7dd8", "#f0a030", "#404448", "#9fd0e8", "#b0b4b8"

    def asm(s, ghost=True):
        it = [(fr, P_, 1), (sd.pusher(p, s), G, 1), (sd.place_coupler(p, co), B, 1), (sd.rod_and_nuts(p), R, 1)]
        if ghost:
            it += [(sd.servo(p), O, 1), (sd.syringe(p, s), S, 0.55)]
        return it
    view("view_iso_full.png", asm(p.stroke), 28, -62, "Syringe at 10 mL (pusher fully back). Grey block = servo, blue = syringe, orange = coupler")
    view("view_iso_empty.png", asm(0), 28, -62, "Syringe at 0 mL (pusher fully forward)")
    view("view_top.png", asm(p.stroke / 2), 89.9, -90, "Top view, mid stroke")
    view("view_back_iso.png", asm(p.stroke / 2), 25, 118, "From the servo side: rod clamp and servo wall")
    view("view_printed_parts.png", [(fr, P_, 1), (sd.Pos(0, -75, 0) * sd.pusher(p, 30), G, 1), (sd.Pos(40, -70, 0) * co, B, 1)], 32, -60,
         "The three printed parts in print orientation")


if __name__ == "__main__":
    main()
