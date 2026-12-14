"""implicit: a signed-distance-field layer for chipbench chips.

A Chip's channels are centre-lines with a width. Here the same network is a FIELD: a grid of numbers, each
the distance in mm from that point to the nearest channel wall (negative inside a channel, zero on the wall).
That buys three things a polyline cannot give:

  bends     smooth_bends(pts, radius) swaps every sharp corner for an arc, and the result is still an
            ordinary point list, so the chip goes through chipbench.check / solve_flow / build_solid unchanged.
  blends    field(chip, k=...) merges channels with a smooth minimum, so junctions and sharp corners get a
            fillet of size about k. blend(a, b, t) morphs one design into another.
  checks    min_wall(chip) reads the thinnest wall between channels that are not meant to touch.

Typical use (run with `uv run` from the chipbench folder):

    import chipbench as cb, implicit as im
    chip = cb.load("designs/mixer_serpentine.py")
    smooth = im.smooth_chip(chip, radius=0.5)       # same chip, arcs instead of corners
    F = im.field(smooth, res=0.02)                  # F.d[iy, ix] in mm; F.x, F.y are the grid coordinates
    outlines = im.contour(F)                        # list of (n, 2) arrays of x, y in mm
    wall = im.min_wall(smooth)                      # {"wall_mm": ..., "at": (x, y)}
    im.to_stl(smooth, F, "out/x/chip.stl")          # printable solid cut from the field

Units are mm. Grid: F.d has shape (ny, nx); F.x[ix] = ix * res, F.y[iy] = iy * res, origin at the chip corner
(or at the corner of `window` if one is given).

What is 2.5D and what is 3D
  field, blend, contour, min_wall, to_stl are 2.5D: one plan-view field, and to_stl cuts its zero contour
  straight down `depth` mm from the top face (ports are through-holes). Every channel gets the same depth.
  tube_field_3d and mesh_3d are true 3D: a round tube along a 3D centre-line (for a channel that hops over
  another), meshed with marching cubes. Nothing connects the 3D tube to the flow solver yet.

Accuracy notes
  Each channel piece is a capsule (round ends), so a channel end is half a width longer than chipbench's
  flat-capped polygon. With k = 0 the field is the exact distance to the union of capsules out to `reach` mm
  and a pixel-accurate distance transform beyond it. With k > 0 the field near joints is slightly lower than
  the true distance (that is the fillet). Keep k smaller than the thinnest wall or neighbours will merge.
  Everything here is geometry and prediction; nothing in this file has been compared with a printed part.
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass

import numpy as np

BIG = 1e6


@dataclass
class Field:
    d: np.ndarray      # (ny, nx) float32, signed distance in mm, negative inside channels
    res: float         # mm per cell
    x: np.ndarray      # (nx,) cell x coordinates
    y: np.ndarray      # (ny,) cell y coordinates

    @property
    def extent(self):
        return (float(self.x[0]), float(self.x[-1]), float(self.y[0]), float(self.y[-1]))


# ---------- centre-lines ----------

def path_length(pts):
    p = np.asarray(pts, float)
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def smooth_bends(pts, radius, step_deg=7.5):
    """Replace each sharp corner of a centre-line with a circular arc of `radius` mm.

    Where a neighbouring segment is too short the arc is clamped: each corner may use at most half of each
    segment it touches, so two corners never fight over the same piece. End points are kept exactly.
    Returns a new list of (x, y). radius <= 0 returns the points unchanged.
    """
    p = [np.asarray(q, float) for q in pts]
    if radius <= 0 or len(p) < 3:
        return [tuple(map(float, q)) for q in p]
    out = [tuple(p[0])]
    for i in range(1, len(p) - 1):
        a, b, c = p[i - 1], p[i], p[i + 1]
        u, v = a - b, c - b
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        if lu < 1e-9 or lv < 1e-9:
            continue
        u, v = u / lu, v / lv
        turn = math.pi - math.acos(float(np.clip(u @ v, -1, 1)))     # 0 = straight on
        if turn < math.radians(1):
            out.append(tuple(b))
            continue
        tan = math.tan(turn / 2)
        cut = min(radius * tan, lu / 2, lv / 2)                       # distance from corner to tangent point
        r = cut / tan
        t0, t1 = b + u * cut, b + v * cut
        bis = (u + v) / np.linalg.norm(u + v)
        centre = b + bis * (r / math.cos(turn / 2))
        a0 = math.atan2(*(t0 - centre)[::-1])
        a1 = math.atan2(*(t1 - centre)[::-1])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        n = max(2, int(math.ceil(abs(math.degrees(da)) / step_deg)))
        for j in range(n + 1):
            ang = a0 + da * j / n
            out.append((float(centre[0] + r * math.cos(ang)), float(centre[1] + r * math.sin(ang))))
    out.append(tuple(p[-1]))
    clean = [out[0]]
    for q in out[1:]:
        if math.hypot(q[0] - clean[-1][0], q[1] - clean[-1][1]) > 1e-9:
            clean.append(q)
    clean[0], clean[-1] = tuple(map(float, p[0])), tuple(map(float, p[-1]))
    return clean


def smooth_chip(chip, radius, name=None):
    """A copy of `chip` with every channel's corners replaced by arcs of `radius` mm (see smooth_bends)."""
    new = copy.deepcopy(chip)
    for c in new.channels:
        c.pts = smooth_bends(c.pts, radius)
    new.name = name or f"{chip.name}_smooth"
    return new


# ---------- the field ----------

def smin(a, b, k):
    """Smooth minimum (polynomial). Equals min(a, b) where the two differ by more than k."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * (k * 0.25)


def _runs(pts, sharp_deg):
    """Split a centre-line at joints sharper than sharp_deg. Inside a run pieces are joined exactly."""
    p = np.asarray(pts, float)
    runs, cur = [], [0]
    for i in range(1, len(p) - 1):
        u, v = p[i] - p[i - 1], p[i + 1] - p[i]
        ang = math.degrees(math.acos(float(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12), -1, 1))))
        cur.append(i)
        if ang > sharp_deg:
            runs.append(cur)
            cur = [i]
    cur.append(len(p) - 1)
    runs.append(cur)
    return [p[r] for r in runs]


def _window(lo, hi, pad, res, nx, ny, ox=0.0, oy=0.0):
    x0 = min(nx, max(0, int(math.floor((lo[0] - pad - ox) / res))))
    x1 = max(x0, min(nx, int(math.ceil((hi[0] + pad - ox) / res)) + 1))
    y0 = min(ny, max(0, int(math.floor((lo[1] - pad - oy) / res))))
    y1 = max(y0, min(ny, int(math.ceil((hi[1] + pad - oy) / res)) + 1))
    return x0, x1, y0, y1


def _capsule(X, Y, a, b, r):
    """Signed distance from grid points to a segment a-b thickened by r."""
    bax, bay = b[0] - a[0], b[1] - a[1]
    L2 = bax * bax + bay * bay
    pax, pay = X - a[0], Y - a[1]
    t = np.clip((pax * bax + pay * bay) / L2, 0.0, 1.0) if L2 > 0 else 0.0
    return np.hypot(pax - t * bax, pay - t * bay) - r


def field(chip, res=0.02, k=0.0, reach=3.0, ports=False, sharp_deg=20.0, channels=None, window=None):
    """Signed distance field of a Chip's channel network on a grid. Negative inside channels.

    res        grid spacing, mm.
    k          blend size, mm. 0 = exact union (sharp inside corners). k > 0 fillets every joint sharper than
               `sharp_deg` and every place two channels meet, by about k. Gentle joints (the short pieces of an
               arc from smooth_bends) are always joined exactly, so arcs do not bulge.
    reach      capsules are evaluated out to this far from each segment; beyond it the field is filled by a
               distance transform (accurate to about one cell). Raise it if you need exact far values.
    ports      also include each port as a disc.
    channels   optional list of channel names to include (default all).
    window     optional (x0, y0, x1, y1) in mm: evaluate on this rectangle instead of the whole chip body
               (for a close-up, or to see past the chip edge).
    Returns a Field. A 75 x 25 mm chip at res 0.02 is 3751 x 1251 cells.
    """
    ox, oy, x1w, y1w = window or (0.0, 0.0, chip.size[0], chip.size[1])
    nx, ny = int(round((x1w - ox) / res)) + 1, int(round((y1w - oy) / res)) + 1
    x = (ox + np.arange(nx) * res).astype(np.float32)
    y = (oy + np.arange(ny) * res).astype(np.float32)
    d = np.full((ny, nx), BIG, np.float32)
    for c in chip.channels:
        if channels is not None and c.name not in channels:
            continue
        r = c.width / 2
        for run in _runs(c.pts, sharp_deg):
            pad = reach + r + k
            X0, X1, Y0, Y1 = _window(run.min(0), run.max(0), pad, res, nx, ny, ox, oy)
            local = np.full((Y1 - Y0, X1 - X0), BIG, np.float32)
            for a, b in zip(run[:-1], run[1:]):
                x0, x1, y0, y1 = _window(np.minimum(a, b), np.maximum(a, b), pad, res, nx, ny, ox, oy)
                sub = local[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
                np.minimum(sub, _capsule(x[None, x0:x1], y[y0:y1, None], a, b, r), out=sub)
            d[Y0:Y1, X0:X1] = smin(d[Y0:Y1, X0:X1], local, k)
    if ports:
        for p in chip.ports:
            a = np.asarray(p.xy, float)
            x0, x1, y0, y1 = _window(a, a, reach + p.dia, res, nx, ny, ox, oy)
            d[y0:y1, x0:x1] = smin(d[y0:y1, x0:x1], _capsule(x[None, x0:x1], y[y0:y1, None], a, a, p.dia / 2), k)
    far = d > reach * 0.8
    if far.any() and (d <= 0).any():
        from scipy.ndimage import distance_transform_edt
        e = (distance_transform_edt(d > 0) * res - res / 2).astype(np.float32)
        w = np.clip((d - reach * 0.6) / (reach * 0.2), 0, 1)          # cross-fade so there is no seam
        d = np.where(d > BIG / 2, e, (1 - w) * d + w * e).astype(np.float32)
    return Field(d, res, x, y)


def blend(field_a, field_b, t):
    """Morph between two fields on the same grid. t = 0 gives a, t = 1 gives b."""
    assert field_a.d.shape == field_b.d.shape, "fields must share a grid (same chip size and res)"
    return Field(((1 - t) * field_a.d + t * field_b.d).astype(np.float32), field_a.res, field_a.x, field_a.y)


def contour(f, level=0.0):
    """Marching-squares outlines of the field at `level` mm. Returns a list of (n, 2) arrays of (x, y) in mm.
    level = 0 is the channel wall; level = 0.25 is the line 0.25 mm outside it."""
    from skimage.measure import find_contours
    return [np.column_stack([c[:, 1] * f.res + f.x[0], c[:, 0] * f.res + f.y[0]]) for c in find_contours(f.d, level)]


def region(f, level=0.0, simplify=0.004):
    """The channel region (field < level) as a shapely geometry, holes handled."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = [Polygon(c) for c in contour(f, level) if len(c) >= 4]
    polys = sorted([p.buffer(0) for p in polys if p.area > 0], key=lambda p: -p.area)
    geom = None
    for p in polys:                                    # even-odd: a loop inside the region is a hole
        geom = p if geom is None else geom.symmetric_difference(p)
    return geom.simplify(simplify) if geom is not None else unary_union([])


# ---------- checks ----------

def min_wall(chip, res=0.05, look=3.0, ratio=3.0):
    """Thinnest wall between channel walls that are not meant to touch, read from distances on a grid.

    For every grid point outside the channels this finds the nearest piece of channel, and the nearest piece
    that is "somewhere else": a different channel, or the same channel at least `ratio` times further away
    along the network than straight across. (Two legs of a Y just after the junction are not a wall; two passes
    of a meander are.) The wall is the smallest sum of the two distances. Walls wider than `look` mm are not
    searched. Returns {"wall_mm": float or None, "at": (x, y) or None}. Accurate to about one cell.
    """
    from shapely.geometry import LineString, Point
    L, W = chip.size[0], chip.size[1]
    nx, ny = int(round(L / res)) + 1, int(round(W / res)) + 1
    x, y = np.arange(nx) * res, np.arange(ny) * res
    lines = [LineString(c.pts) for c in chip.channels]
    n = len(lines)
    junc = np.full((n, n), np.nan)                     # junc[i, j]: arc-length on i where it meets j
    for i in range(n):
        for j in range(n):
            if i != j and lines[i].distance(lines[j]) <= (chip.channels[i].width + chip.channels[j].width) / 2:
                from shapely.ops import nearest_points
                junc[i, j] = lines[i].project(nearest_points(lines[i], lines[j])[0])
    segs = []
    for ci, c in enumerate(chip.channels):
        p = np.asarray(c.pts, float)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        segs += [(ci, p[i], p[i + 1], s[i], c.width / 2) for i in range(len(p) - 1)]

    def evaluate(seg):
        ci, a, b, s0, r = seg
        x0, x1, y0, y1 = _window(np.minimum(a, b), np.maximum(a, b), look + r, res, nx, ny)
        X, Y = x[None, x0:x1], y[y0:y1, None]
        ba = b - a
        L2 = float(ba @ ba)
        t = np.clip(((X - a[0]) * ba[0] + (Y - a[1]) * ba[1]) / L2, 0, 1) if L2 > 0 else np.zeros((y1 - y0, x1 - x0))
        dist = np.hypot(X - a[0] - t * ba[0], Y - a[1] - t * ba[1]) - r
        return (slice(y0, y1), slice(x0, x1)), dist, s0 + t * math.sqrt(L2)

    d1 = np.full((ny, nx), BIG)
    c1 = np.full((ny, nx), -1)
    s1 = np.zeros((ny, nx))
    for seg in segs:
        win, dist, s = evaluate(seg)
        better = dist < d1[win]
        d1[win] = np.where(better, dist, d1[win])
        c1[win] = np.where(better, seg[0], c1[win])
        s1[win] = np.where(better, s, s1[win])
    d2 = np.full((ny, nx), BIG)
    for seg in segs:
        win, dist, s = evaluate(seg)
        ci, r = seg[0], seg[4]
        cc, ss, dd = c1[win], s1[win], d1[win]
        across = dist + dd + r + r                      # roughly centre-line to centre-line
        along = np.abs(s - ss)                          # same channel
        other = np.full(along.shape, BIG)               # different channels: far unless they share a junction
        for cj in np.unique(cc):
            if cj >= 0 and cj != ci:
                m = cc == cj
                if not np.isnan(junc[ci, cj]):
                    other[m] = (np.abs(s - junc[ci, cj]) + np.abs(ss - junc[cj, ci]))[m]
        path = np.where(cc == ci, along, other)
        ok = (path > ratio * across) & (dist > 0) & (dd > 0)
        d2[win] = np.where(ok & (dist < d2[win]), dist, d2[win])
    wall = np.where(d2 < BIG / 2, d1 + d2, BIG)
    iy, ix = np.unravel_index(np.argmin(wall), wall.shape)
    if wall[iy, ix] > look:
        return {"wall_mm": None, "at": None}
    return {"wall_mm": float(wall[iy, ix]), "at": (float(x[ix]), float(y[iy]))}


# ---------- solids ----------

def to_stl(chip, f, path, depth=None, tolerance=0.01):
    """Write a printable solid cut from the field (2.5D): the body box, the region where the field is negative
    cut `depth` mm down from the top face (default: the deepest channel), and each port as a through-hole.
    Uses build123d like chipbench.build_solid. Returns {"valid", "solids", "void_ul", "watertight", "faces"}.
    """
    from build123d import Align, Box, Cylinder, Polygon, Pos, export_stl, extrude
    L, W, T = chip.size
    depth = depth or max(c.depth for c in chip.channels)
    part = Box(L, W, T, align=(Align.MIN, Align.MIN, Align.MIN))
    geom = region(f)
    for g in getattr(geom, "geoms", [geom]):
        sk = Polygon(*list(g.exterior.coords)[:-1], align=None)
        for hole in g.interiors:
            sk -= Polygon(*list(hole.coords)[:-1], align=None)
        part -= extrude(Pos(0, 0, T - depth) * sk, amount=depth + 0.01)
    for p in chip.ports:
        part -= Pos(p.xy[0], p.xy[1], -0.01) * Cylinder(p.dia / 2, T + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN))
    export_stl(part, str(path), tolerance=tolerance, angular_tolerance=0.1)
    import trimesh
    m = trimesh.load(str(path))
    return {"valid": bool(part.is_valid), "solids": len(part.solids()), "void_ul": round(L * W * T - part.volume, 3),
            "watertight": bool(m.is_watertight), "bodies": int(m.body_count), "faces": int(len(m.faces))}


def tube_field_3d(pts, radius, bounds, res=0.05, k=0.0):
    """True 3D: signed distance to a round tube of `radius` along a 3D centre-line [(x, y, z), ...], e.g. a
    channel that hops over another one. bounds = ((x0, y0, z0), (x1, y1, z1)). Returns (d, origin, res) with
    d[ix, iy, iz]. Combine two tubes with smin(d1, d2, k); mesh with mesh_3d."""
    lo, hi = np.asarray(bounds[0], float), np.asarray(bounds[1], float)
    ax = [np.arange(lo[i], hi[i] + res / 2, res, dtype=np.float32) for i in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing="ij", sparse=True)
    d = np.full((len(ax[0]), len(ax[1]), len(ax[2])), BIG, np.float32)
    p = np.asarray(pts, float)
    for a, b in zip(p[:-1], p[1:]):
        ba = b - a
        L2 = float(ba @ ba)
        t = np.clip(((X - a[0]) * ba[0] + (Y - a[1]) * ba[1] + (Z - a[2]) * ba[2]) / L2, 0, 1)
        seg = np.sqrt((X - a[0] - t * ba[0]) ** 2 + (Y - a[1] - t * ba[1]) ** 2 + (Z - a[2] - t * ba[2]) ** 2) - radius
        d = smin(d, seg.astype(np.float32), k)
    return d, lo, res


def mesh_3d(d, origin, res, level=0.0):
    """Marching-cubes surface of a 3D field as a trimesh.Trimesh (the void of the tube, not the chip body)."""
    import trimesh
    from skimage.measure import marching_cubes
    v, faces, _, _ = marching_cubes(d, level, spacing=(res, res, res))
    m = trimesh.Trimesh(v + np.asarray(origin), faces, process=False)
    if m.volume < 0:
        m.invert()
    return m


# ---------- self-test ----------

if __name__ == "__main__":
    from pathlib import Path
    import chipbench as cb

    HERE = Path(__file__).parent
    T = {}

    def timed(label, fn):
        t0 = time.time()
        out = fn()
        T[label] = time.time() - t0
        return out

    # 1. a straight channel has the width it was given
    test = cb.Chip("straight", "form_open", (20, 6, 4), [cb.Channel([(3, 3), (17, 3)], 0.5, 0.5, "c")], [])
    F = field(test, res=0.02)
    col = F.d[:, int(10 / 0.02)]
    yy = F.y
    cross = [yy[i] + (0 - col[i]) / (col[i + 1] - col[i]) * 0.02 for i in range(len(col) - 1) if (col[i] < 0) != (col[i + 1] < 0)]
    print(f"straight channel: asked 0.500 mm, zero contour measures {cross[1] - cross[0]:.4f} mm")

    # 2. smooth bends keep the end points
    chip = cb.load(str(HERE / "designs" / "mixer_serpentine.py"))
    smooth = timed("smooth_bends", lambda: smooth_chip(chip, 0.5))
    for a, b in zip(chip.channels, smooth.channels):
        assert a.pts[0] == tuple(b.pts[0]) or np.allclose(a.pts[0], b.pts[0]), "start moved"
        assert np.allclose(a.pts[-1], b.pts[-1]), "end moved"
    print("smooth_bends: end points of every channel unchanged")

    # 3. before / after: length, predicted flow, checks, wall
    def summary(c):
        flows = cb.solve_flow(c)
        mix = next(ch for ch in c.channels if ch.name == "mix")
        checks = cb.check(c)
        return {"mix_len_mm": path_length(mix.pts), "q_ul_min": cb.channel_q(flows, "mix"),
                "checks": f"{sum(k['pass'] for k in checks)}/{len(checks)}",
                "failed": [k["check"] for k in checks if not k["pass"]], "wall": min_wall(c)}
    before = timed("summary sharp (check + flow + min_wall)", lambda: summary(chip))
    after = timed("summary smooth (check + flow + min_wall)", lambda: summary(smooth))
    for label, s in (("sharp ", before), ("smooth", after)):
        print(f"{label}: mix length {s['mix_len_mm']:.1f} mm, predicted flow {s['q_ul_min']:.1f} uL/min, "
              f"checks {s['checks']} {s['failed'] or ''}, min wall {s['wall']['wall_mm']:.3f} mm at {s['wall']['at']}")

    # 4. field + STL
    Fs = timed("field 75x25 mm @ 0.02 (smooth chip)", lambda: field(smooth, res=0.02))
    timed("field 75x25 mm @ 0.02 (sharp chip, k=0.3)", lambda: field(chip, res=0.02, k=0.3))
    timed("contour", lambda: contour(Fs))
    out = HERE / "out" / "mixer_serpentine_smooth"
    out.mkdir(parents=True, exist_ok=True)
    info = timed("to_stl", lambda: to_stl(smooth, Fs, out / "chip.stl"))
    print(f"field grid {Fs.d.shape[1]} x {Fs.d.shape[0]}; STL {out / 'chip.stl'}: {info}")

    # 5. 3D bridge: one tube hops over another
    def bridge():
        box = ((0, 0, 0), (8, 4, 2.4))
        low = tube_field_3d([(4, 0.4, 0.6), (4, 3.6, 0.6)], 0.3, box, 0.05)[0]
        hop = tube_field_3d([(0.5, 2, 0.6), (2.5, 2, 0.6), (3.3, 2, 1.7), (4.7, 2, 1.7), (5.5, 2, 0.6), (7.5, 2, 0.6)], 0.3, box, 0.05, k=0.3)[0]
        gap = float((low + hop).min())
        m = mesh_3d(np.minimum(low, hop), box[0], 0.05)
        m.export(out / "bridge_void.stl")
        return gap, m
    gap, m = timed("3D bridge (2 tubes, marching cubes)", bridge)
    print(f"3D bridge: wall between the two tubes {gap:.3f} mm, void mesh watertight {m.is_watertight}, "
          f"bodies {m.body_count}, {len(m.faces)} faces")
    print("timings (s): " + ", ".join(f"{k} {v:.2f}" for k, v in T.items()))
