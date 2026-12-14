"""Read plate2.3mf back and test every chip against its design: channels open at the face, solid beneath,
ports open right through, counterbore present. Then draw the plate from slices of the 3MF itself."""
import json, sys
from pathlib import Path
import numpy as np, trimesh
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "designs"))
import plate2, coupon_v2, chipbench as cb
from shapely.geometry import LineString

import zipfile, xml.etree.ElementTree as ET
def read_3mf(path):
    """Minimal 3MF reader (no lxml needed): every mesh object, with its build-item transform applied."""
    z = zipfile.ZipFile(path); name = [n for n in z.namelist() if n.endswith(".model")][0]
    root = ET.fromstring(z.read(name)); ns = {"m": root.tag.split("}")[0][1:]}
    objs = {}
    for o in root.findall(".//m:object", ns):
        me = o.find("m:mesh", ns)
        if me is None: continue
        v = np.array([[float(t.get(k)) for k in "xyz"] for t in me.find("m:vertices", ns)])
        f = np.array([[int(t.get(k)) for k in ("v1", "v2", "v3")] for t in me.find("m:triangles", ns)])
        objs[o.get("id")] = (v, f)
    out = []
    for it in root.findall(".//m:build/m:item", ns):
        v, f = objs[it.get("objectid")]
        if it.get("transform"):
            t = np.array([float(x) for x in it.get("transform").split()]).reshape(4, 3); v = v @ t[:3] + t[3]
        out.append(trimesh.Trimesh(v, f, process=True))
    return out
meshes = read_3mf(ROOT / "out/plate2/plate2.3mf")
info = json.load(open(ROOT / "out/plate2/plate2.json"))["chips"]
print("objects in 3MF:", len(meshes), " watertight:", sum(m.is_watertight for m in meshes))
D = plate2.designs()
def find(rec):
    for m in meshes:
        b = m.bounds
        if abs(b[0][0] - rec["x"][0]) < 0.05 and abs(b[0][1] - rec["y"][0]) < 0.05 and abs(b[1][2] - rec["z_top"]) < 0.05:
            return m
ok_all = True
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(16, 10.4)); ax.add_patch(plt.Rectangle((0, 0), 200, 125, fc="#e5e0d5", ec="#999"))
for rec in info:
    m = find(rec); assert m is not None, rec["name"]
    chip = D[rec["label"]] or coupon_v2.chip()
    bore = 1.3 if D[rec["label"]] is None else (1.5 if rec["standing"] else 1.4)
    X0, Y0 = rec["x"][0], rec["y"][0]
    to = (lambda p, z: (X0 + z, Y0 + p[0], p[1])) if rec["standing"] else (lambda p, z: (X0 + p[0], Y0 + p[1], z))
    open_pts, solid_pts = [], []
    for c in chip.channels:
        ls = LineString(c.pts)
        for f in (0.3, 0.5, 0.7):
            q = ls.interpolate(f, normalized=True); q = (q.x, q.y)
            if any(np.hypot(q[0] - p.xy[0], q[1] - p.xy[1]) < 1.6 for p in chip.ports): continue
            if any(o is not c and cb.chan_poly(o).buffer(0.05).contains(ls.interpolate(f, normalized=True)) for o in chip.channels): continue
            open_pts.append(to(q, 4.0 - min(0.05, c.depth / 2))); open_pts.append(to(q, 4.0 - c.depth + 0.03)); solid_pts.append(to(q, 4.0 - c.depth - 0.1))
    for p in chip.ports:
        for z in (0.25, 2.0, 3.9): open_pts.append(to(p.xy, z))
        solid_pts.append(to((p.xy[0] + bore / 2 + 0.12, p.xy[1]), 2.0) if True else None)
        open_pts.append(to((p.xy[0] + 0.85, p.xy[1]), 0.25))                      # inside the 2.0 mm counterbore
    o = m.contains(np.array(open_pts)); s = m.contains(np.array(solid_pts))
    good = (not o.any()) and s.all() and m.is_watertight
    ok_all &= good
    print(f"{rec['name']:22s} open-points wrongly solid: {int(o.sum())}/{len(o)}   solid-points wrongly open: {int((~s).sum())}/{len(s)}   {'OK' if good else 'PROBLEM'}")
    if rec["standing"]:
        ax.add_patch(plt.Rectangle((X0, Y0), 4, 75, fc="#fbf9f4", ec="#333", lw=0.6))
    else:
        sec = m.section(plane_origin=[0, 0, 3.97], plane_normal=[0, 0, 1])
        for e in sec.discrete:
            ax.plot(e[:, 0], e[:, 1], color="#2d5ca6", lw=0.5)
        ax.text(X0 + 37.5, Y0 - 1.5, rec["label"], ha="center", va="top", fontsize=7, color="#555")
ax.text(177, 104, "six chips\nstanding\non edge", ha="center", fontsize=8, color="#555")
ax.set_xlim(-2, 202); ax.set_ylim(-2, 127); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("plate2.3mf, sliced 0.03 mm below the channel face. Designs only; nothing printed.", fontsize=10)
fig.savefig(ROOT / "out/plate2/plate2.png", dpi=150, bbox_inches="tight")
print("ALL OK" if ok_all else "PROBLEMS FOUND")
