"""Read plate3.3mf back and test each chip: channels open at the recess floor and solid beneath, recess present,
riser / buried passage / bore / tapered socket open, boss wall solid. Then draw a top slice and one lengthwise cut."""
import json, sys, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np, trimesh
from shapely.geometry import LineString
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "designs"))
import plate3 as P, chipbench as cb

def read_3mf(path):
    z = zipfile.ZipFile(path); root = ET.fromstring(z.read([n for n in z.namelist() if n.endswith(".model")][0])); ns = {"m": root.tag.split("}")[0][1:]}
    objs = {}
    for o in root.findall(".//m:object", ns):
        me = o.find("m:mesh", ns)
        if me is None: continue
        objs[o.get("id")] = (np.array([[float(t.get(k)) for k in "xyz"] for t in me.find("m:vertices", ns)]),
                             np.array([[int(t.get(k)) for k in ("v1", "v2", "v3")] for t in me.find("m:triangles", ns)]))
    out = []
    for it in root.findall(".//m:build/m:item", ns):
        v, f = objs[it.get("objectid")]
        if it.get("transform"):
            t = np.array([float(x) for x in it.get("transform").split()]).reshape(4, 3); v = v @ t[:3] + t[3]
        out.append(trimesh.Trimesh(v, f, process=True))
    return out

meshes = read_3mf(ROOT / "out/plate3/plate3.3mf")
meta = json.load(open(ROOT / "out/plate3/plate3.json")); parts = meta["parts"]
print("objects in 3MF:", len(meshes), " watertight:", sum(m.is_watertight for m in meshes))
def find(rec):
    for m in meshes:
        b = m.bounds
        if abs(b[0][0] - rec["x"][0]) < 0.05 and abs(b[0][1] - rec["y"][0]) < 0.05 and abs(b[1][2] - rec["z_top"]) < 0.05: return m
D = P.designs(); ok_all = True
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, (ax, ax2) = plt.subplots(2, 1, figsize=(16, 13.2), gridspec_kw={"height_ratios": [4.2, 1]})
ax.add_patch(plt.Rectangle((0, 0), 200, 125, fc="#e5e0d5", ec="#999"))
for rec in parts:
    m = find(rec); assert m is not None, rec["name"]
    X0, Y0 = rec["x"][0], rec["y"][0]
    if rec["kind"] == "lid":
        ext = (m.bounds[1] - m.bounds[0]).round(2).tolist(); good = m.is_watertight
        print(f"{rec['name']:20s} lid, size {ext}  {'OK' if good else 'PROBLEM'}"); ok_all &= good
        ax.add_patch(plt.Rectangle((X0, Y0), ext[0], ext[1], fc="#fbf9f4", ec="#333", lw=0.8)); ax.text(X0 + ext[0] / 2, Y0 + ext[1] / 2, "lid", ha="center", va="center", fontsize=8, color="#555", rotation=90 if ext[1] > ext[0] else 0)
        continue
    c = P.shifted(D[rec["label"]])
    to = (lambda x, y, z: (X0 + P.W - y, Y0 + x, z)) if rec.get("quarter_turn") else (lambda x, y, z: (X0 + x, Y0 + y, z))
    op, so = [], []
    for ch in c.channels:
        ls = LineString(ch.pts)
        for f in (0.2, 0.35, 0.5, 0.65, 0.8):
            q = ls.interpolate(f, normalized=True)
            if any(np.hypot(q.x - p.xy[0], q.y - p.xy[1]) < 2.2 for p in c.ports): continue
            if any(o is not ch and cb.chan_poly(o).buffer(0.05).contains(q) for o in c.channels): continue
            op += [to(q.x, q.y, P.FLOOR_Z - min(0.05, ch.depth / 2)), to(q.x, q.y, P.FLOOR_Z - ch.depth + 0.03)]; so.append(to(q.x, q.y, P.FLOOR_Z - ch.depth - 0.12))
    op += [to(43, 0.6, P.T - 0.2), to(43, 24.4, P.T - 0.2), to(43, 12.5, P.T + 0.3)]          # the recess is there
    so += [to(P.REC_X0 - 1.0, 0.6, P.T - 0.2), to(P.REC_X1 + 1.0, 0.6, P.T - 0.2), to(P.REC_X1 - 1.0, 0.6, P.FLOOR_Z - 0.2)]            # recess floor is solid just below (taken clear of the pry slots)
    for px_, side in rec.get("pry_slots", []):
        yy = 0.5 if side == 0 else P.W - 0.5
        op.append(to(px_ + P.PRY_W / 2, yy, P.FLOOR_Z - 0.6)); so.append(to(px_ + P.PRY_W / 2, yy, P.FLOOR_Z - P.PRY_DEEP - 0.25)); so.append(to(px_ + P.PRY_W / 2, P.PRY_IN + 0.4 if side == 0 else P.W - P.PRY_IN - 0.4, P.FLOOR_Z - 0.6))
    op += [to(0.12, 12.5, 0.12), to(43, 0.12, 0.12)]; so += [to(0.9, 12.5, 0.12), to(43, 0.9, 0.12)]      # release chamfer round the base
    socks = [(p.xy[0], p.xy[1]) + P.boss_of(p) + (P.LUER_MOUTH, True) for p in c.ports] + [(None, None, x, y, mth, False) for x, y, mth in rec["test_sockets"]]
    for px, py, bx, by, mouth, live in socks:
        r = lambda h: (mouth - P.LUER_TAPER * (P.BOSS_H - h)) / 2            # socket radius at height h above the block
        op += [to(bx, by, P.T + 4), to(bx + r(8.0) - 0.12, by, P.T + 8.0), to(bx + r(0.5) - 0.12, by, P.T + 0.5), to(bx, by + P.BOSS_OD / 2 + 0.3, P.T + 4)]
        so += [to(bx + r(8.0) + 0.12, by, P.T + 8.0), to(bx + r(0.5) + 0.12, by, P.T + 0.5), to(bx, by + P.BOSS_OD / 2 - 0.25, P.T + 4)]
        if live:
            mx = (bx + px) / 2
            op += [to(bx, by, 3.6), to(mx, by, P.TUN_Z), to(mx, by, P.TUN_Z + P.TUNNEL / 2 - 0.1), to(px, py, P.FLOOR_Z - 0.3), to(px, py, P.TUN_Z)]
            so += [to(mx, by, P.TUN_Z + P.TUNNEL / 2 + 0.25), to(mx, by, P.TUN_Z - P.TUNNEL / 2 - 0.25), to(mx, by + P.TUNNEL / 2 + 0.3, P.TUN_Z), to(bx, by, P.TUN_Z - P.BORE / 2 - 0.3)]
        else:
            so += [to(bx, by, P.T - 0.3)]                                   # test sockets are blind
    o = m.contains(np.array(op)); s = m.contains(np.array(so)); good = (not o.any()) and s.all() and m.is_watertight; ok_all &= good
    print(f"{rec['name']:20s} open-points wrongly solid {int(o.sum())}/{len(o)}   solid-points wrongly open {int((~s).sum())}/{len(s)}   {'OK' if good else 'PROBLEM'}")
    if not good:
        print("   bad open:", [tuple(np.round(np.array(op[i]) - [X0, Y0, 0], 2)) for i in np.where(o)[0][:6]], " bad solid:", [tuple(np.round(np.array(so[i]) - [X0, Y0, 0], 2)) for i in np.where(~s)[0][:6]])
    for z, col, lw in ((P.FLOOR_Z - 0.03, "#2d5ca6", 0.5), (P.T + 4, "#a5352a", 0.6)):
        sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        for e in sec.discrete: ax.plot(e[:, 0], e[:, 1], color=col, lw=lw)
    if not rec.get("quarter_turn"): ax.text(X0 + 43.5, Y0 - 1.3, rec["label"], ha="center", va="top", fontsize=7, color="#555")
    if rec["label"] == "MIX PAD":
        y = Y0 + c.ports[0].xy[1]
        sec = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
        for e in sec.discrete: ax2.plot(e[:, 0] - X0, e[:, 2], color="#1e1c19", lw=0.8)
ax.set_xlim(-2, 202); ax.set_ylim(-2, 127); ax.set_aspect("equal"); ax.axis("off")
ax.set_title("plate3.3mf. Blue: slice just under the recess floor (channels, risers). Red: slice through the Luer bosses. Designs only; nothing printed.", fontsize=10)
ax2.set_aspect("equal"); ax2.set_xlim(-1, 88); ax2.set_ylim(-0.5, 14.5); ax2.set_title("Lengthwise cut through one inlet of MIX PAD: socket, bore, buried passage, riser, recess (mm)", fontsize=10)
fig.savefig(ROOT / "out/plate3/plate3.png", dpi=140, bbox_inches="tight")
print("ALL OK" if ok_all else "PROBLEMS FOUND")
