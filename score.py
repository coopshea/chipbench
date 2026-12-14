"""Score a chip from its solid alone, so any design method can be compared with any other.

    uv run score.py candidate.step --key bench/keys/t1_tjunction.py [--process form_enclosed]

The candidate is a STEP (or STL) file. The key is a chipbench design file; it is built to a solid
and run through the same extraction, so both sides are measured the same way.

Extraction: slice the solid every 0.05 mm in Z, rasterise the empty space at 0.02 mm per pixel,
and stack the slices into a depth map. Everything below is read off that map:
  ports       holes that reach the top or bottom face
  topology    separate networks, closed loops
  width       2 x distance-to-wall along the centre-line (ports excluded)
  length      centre-line length
  depth       median void depth along the centre-line
  IoU         overlap of the top-view footprint with the key (only meaningful when the task fixes the layout)
Not covered: wall thickness between channels, 3D crossings, surface finish, whether it works wet.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import yaml
from scipy.stats import wasserstein_distance
from skimage.morphology import skeletonize

HERE = Path(__file__).parent
PX, DZ = 0.02, 0.05


def load_mesh(path):
    import trimesh
    path = Path(path)
    if path.suffix.lower() in (".step", ".stp"):
        from build123d import export_stl, import_step
        shape = import_step(str(path))
        solids = shape.solids()
        tmp = Path(tempfile.mkdtemp()) / "c.stl"
        export_stl(shape, str(tmp), tolerance=0.005, angular_tolerance=0.05)
        mesh = trimesh.load(str(tmp), force="mesh")
        return mesh, len(solids)
    mesh = trimesh.load(str(path), force="mesh")
    return mesh, len(mesh.split(only_watertight=False))


def extract(mesh):
    ext = mesh.extents
    order = np.argsort(-ext)                      # longest -> X, thinnest -> Z
    mesh = mesh.copy()
    mesh.vertices = mesh.vertices[:, order] - mesh.bounds[0][order]
    if np.linalg.det(np.eye(3)[order]) < 0:
        mesh.invert()
    L, W, T = mesh.extents
    nx, ny = int(round(L / PX)), int(round(W / PX))
    heights = np.arange(DZ / 2, T, DZ)
    depth = np.zeros((ny, nx), np.float32)
    faces = {}
    sections = mesh.section_multiplane([0, 0, 0], [0, 0, 1], heights)
    for h, sec in zip(heights, sections):
        solid = np.zeros((ny, nx), np.uint8)
        if sec is not None:
            M = sec.metadata["to_3D"]
            for poly in sec.polygons_full:
                def xy(coords):
                    c = np.asarray(coords)
                    p = (M @ np.c_[c, np.zeros(len(c)), np.ones(len(c))].T).T[:, :2]
                    return np.round(p / PX).astype(np.int32)
                cv2.fillPoly(solid, [xy(poly.exterior.coords)], 1)
                for hole in poly.interiors:
                    cv2.fillPoly(solid, [xy(hole.coords)], 0)
        void = 1 - solid
        depth += void * DZ
        if h == heights[0]:
            faces["bottom"] = void
        if h == heights[-1]:
            faces["top"] = void
    return {"size": (float(L), float(W), float(T)), "depth": depth, "faces": faces,
            "watertight": bool(mesh.is_watertight)}


def _clean(mask, min_mm2=0.05):
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    keep = np.zeros_like(mask, bool)
    for k in range(1, n):
        if st[k, cv2.CC_STAT_AREA] * PX * PX >= min_mm2:
            keep |= lab == k
    return keep


def _skel_len(sk):
    s = sk.astype(np.uint8)
    orth = (s[:, :-1] & s[:, 1:]).sum() + (s[:-1] & s[1:]).sum()
    d1 = s[:-1, :-1] & s[1:, 1:] & ~(s[:-1, 1:] | s[1:, :-1]).astype(bool)
    d2 = s[:-1, 1:] & s[1:, :-1] & ~(s[:-1, :-1] | s[1:, 1:]).astype(bool)
    return float(PX * (orth + np.sqrt(2) * (d1.sum() + d2.sum())))


def features(ex):
    depth = ex["depth"]
    foot = _clean(depth > 0.1)
    area = foot.sum()
    ports, open_face, port_mask = [], None, np.zeros_like(foot)
    for name, void in ex["faces"].items():
        v = _clean(void.astype(bool) & foot)
        if area and v.sum() > 0.6 * area:
            open_face = name
            continue
        n, lab, st, cen = cv2.connectedComponentsWithStats(v.astype(np.uint8), connectivity=8)
        for k in range(1, n):
            ports.append({"face": name, "x": round(float(cen[k][0] * PX), 2), "y": round(float(cen[k][1] * PX), 2),
                          "dia": round(float(2 * np.sqrt(st[k, cv2.CC_STAT_AREA] * PX * PX / np.pi)), 2)})
            port_mask |= lab == k
    n_comp = cv2.connectedComponents(foot.astype(np.uint8), connectivity=8)[0] - 1
    pad = np.pad(~foot, 1, constant_values=True)
    n, lab, st, _ = cv2.connectedComponentsWithStats(pad.astype(np.uint8), connectivity=4)
    loops = sum(1 for k in range(1, n) if k != lab[0, 0] and st[k, cv2.CC_STAT_AREA] * PX * PX >= 0.05)
    out = {"size": [round(v, 2) for v in ex["size"]], "watertight": ex["watertight"],
           "open_face": open_face, "ports": ports, "n_ports": len(ports), "networks": int(n_comp), "loops": int(loops),
           "void_ul": round(float(depth.sum() * PX * PX), 2), "_foot": foot}
    if area == 0:
        return out
    dt = cv2.distanceTransform(foot.astype(np.uint8), cv2.DIST_L2, 5)
    sk = skeletonize(foot)
    r = int(round(0.4 / PX))
    near_port = cv2.dilate(port_mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2)) > 0
    sel = sk & ~near_port
    w = 2 * dt[sel] * PX
    if len(w):
        out.update({"width_median": round(float(np.median(w)), 3), "width_p02": round(float(np.percentile(w, 2)), 3),
                    "width_p98": round(float(np.percentile(w, 98)), 3),
                    "depth_median": round(float(np.median(depth[sel])), 3),
                    "length_mm": round(_skel_len(sel), 1), "_w": w})
    return out


def iou(a, b):
    best = 0.0
    variants = [a, a[::-1], a[:, ::-1], a[::-1, ::-1]]
    if abs(a.shape[0] - a.shape[1]) < 0.02 * a.shape[0]:
        variants += [v.T for v in variants]
    for v in variants:
        h, w = max(v.shape[0], b.shape[0]), max(v.shape[1], b.shape[1])
        A = np.zeros((h, w), bool); B = np.zeros((h, w), bool)
        A[:v.shape[0], :v.shape[1]] = v; B[:b.shape[0], :b.shape[1]] = b
        u = (A | B).sum()
        best = max(best, float((A & B).sum() / u) if u else 0.0)
    return best


def key_solid(key_path):
    sys.path.insert(0, str(HERE))
    import chipbench
    chip = chipbench.load(key_path)
    from build123d import export_step
    tmp = Path(tempfile.mkdtemp()) / "key.step"
    export_step(chipbench.build_solid(chip), str(tmp))
    return tmp, chip


def score(candidate, key_path, process=None, layout_fixed=False):
    res = {"candidate": str(candidate), "key": str(key_path)}
    try:
        mesh, n_solids = load_mesh(candidate)
    except Exception as e:  # unreadable file is a result, not a crash
        return {**res, "loaded": False, "error": repr(e)[:300], "pass": False}
    key_step, chip = key_solid(key_path)
    kmesh, _ = load_mesh(key_step)
    c, k = features(extract(mesh)), features(extract(kmesh))
    limit = yaml.safe_load((HERE / "process.yaml").read_text())[process or chip.process]["min_width"]
    m = {"loaded": True, "solids": n_solids,
         "ports": [c["n_ports"], k["n_ports"]], "networks": [c["networks"], k["networks"]],
         "loops": [c["loops"], k["loops"]], "open_face": [c["open_face"], k["open_face"]],
         "size": [c["size"], k["size"]], "void_ul": [c["void_ul"], k["void_ul"]]}
    if "_w" in c and "_w" in k:
        m.update({"width_median": [c["width_median"], k["width_median"]],
                  "width_emd_mm": round(float(wasserstein_distance(c["_w"], k["_w"])), 3),
                  "width_min_p02": [c["width_p02"], limit],
                  "depth_median": [c["depth_median"], k["depth_median"]],
                  "length_mm": [c["length_mm"], k["length_mm"]],
                  "length_err_pct": round(100 * (c["length_mm"] - k["length_mm"]) / k["length_mm"], 1)})
    m["footprint_iou"] = round(iou(c["_foot"], k["_foot"]), 3)
    g = {"one_solid": n_solids == 1 and c["watertight"],
         "topology": m["ports"][0] == m["ports"][1] and m["networks"][0] == m["networks"][1]
                     and m["loops"][0] == m["loops"][1] and m["open_face"][0] == m["open_face"][1]}
    if "width_emd_mm" in m:
        g["width"] = m["width_emd_mm"] <= 0.10 * k["width_median"]
        g["depth"] = abs(c["depth_median"] - k["depth_median"]) <= 0.10 * k["depth_median"]
        g["length"] = abs(m["length_err_pct"]) <= 15
        g["printable_min_width"] = c["width_p02"] >= 0.9 * limit
    else:
        g.update({"width": False, "depth": False, "length": False, "printable_min_width": False})
    if layout_fixed:
        g["layout"] = m["footprint_iou"] >= 0.8
    return {**res, **m, "gates": g, "gates_passed": sum(g.values()), "gates_total": len(g), "pass": all(g.values()),
            "candidate_ports": c["ports"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("candidate"); ap.add_argument("--key", required=True)
    ap.add_argument("--process"); ap.add_argument("--layout-fixed", action="store_true")
    a = ap.parse_args()
    print(json.dumps(score(a.candidate, a.key, a.process, a.layout_fixed), indent=1))


if __name__ == "__main__":
    main()
