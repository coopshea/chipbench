"""Building blocks for chip designs. Each returns centre-line points or Channel objects for chipbench.

    serpentine(p0, p1, length, width, ...)   meander between two points with a target centre-line length
    route(chip, a, b, width, ...)            right-angle path from a to b that keeps clear of existing channels
    manifold(p0, p1, ...)                    straight header channel
"""
from __future__ import annotations

import heapq
import math

import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from chipbench import PROCESS, Channel, Chip, chan_poly


def path_length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts[:-1], pts[1:]))


def serpentine(p0, p1, length, width, min_wall=0.5, lead=1.0, max_amp=None):
    """Points for a meander from p0 to p1 (any direction) whose centre-line is `length` mm long.
    Passes run across the p0-p1 axis. Raises ValueError if it cannot fit with the wall given."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    span = float(np.linalg.norm(p1 - p0))
    u = (p1 - p0) / span
    v = np.array([-u[1], u[0]])
    extra = length - span
    if extra < 0:
        raise ValueError(f"length {length} is shorter than the straight distance {span:.1f}")
    if extra < 1e-9:
        return [tuple(p0), tuple(p1)]
    pitch = width + min_wall
    n_max = int((span - 2 * lead) // pitch) + 1          # number of cross passes that fit
    for n in range(2, n_max + 1):
        # n passes: first and last are half-amplitude legs from/to the axis, the rest full swings
        amp = extra / (2 * (n - 1))
        if max_amp is None or amp <= max_amp:
            if max_amp is None and n < n_max and amp > 4 * pitch * n:
                continue                                  # prefer more, shorter passes
            step = (span - 2 * lead) / (n - 1)
            pts, side = [(0.0, 0.0), (lead, 0.0)], 1
            for i in range(n):
                a = lead + i * step
                if i == 0:
                    pts.append((a, side * amp))
                elif i == n - 1:
                    pts += [(a, pts[-1][1]), (a, 0.0)]
                else:
                    pts += [(a, pts[-1][1]), (a, -pts[-1][1])]
            pts.append((span, 0.0))
            out = [tuple(p0 + a * u + b * v) for a, b in pts]
            dedup = [out[0]] + [q for p, q in zip(out[:-1], out[1:]) if math.dist(p, q) > 1e-9]
            return dedup
    raise ValueError(f"cannot fit {length} mm between points {span:.1f} mm apart "
                     f"(max_amp={max_amp}, pitch {pitch}); move the ends apart or allow a larger amplitude")


def manifold(p0, p1, width, depth, name, mu_mPas=1.0):
    return Channel([tuple(p0), tuple(p1)], width, depth, name, mu_mPas)


def route(chip: Chip, a, b, width, grid=0.25, clearance=None, turn_cost=2.0):
    """Right-angle route from a to b avoiding channels already in `chip`. Returns centre-line points.
    Existing channels that touch a or b are allowed at their own end (so you can route from a junction)."""
    P = PROCESS[chip.process]
    clearance = P["min_wall"] if clearance is None else clearance
    L, W, _ = chip.size
    m = P["edge_margin"] + width / 2
    keep = [chan_poly(c).buffer(width / 2 + clearance) for c in chip.channels]
    blocked = unary_union(keep) if keep else None
    free_ends = [Point(a).buffer(width + clearance + grid), Point(b).buffer(width + clearance + grid)]
    nx, ny = int(L / grid) + 1, int(W / grid) + 1

    def ok(i, j):
        x, y = i * grid, j * grid
        if not (m <= x <= L - m and m <= y <= W - m):
            return False
        p = Point(x, y)
        return blocked is None or not blocked.contains(p) or any(f.contains(p) for f in free_ends)

    s = (round(a[0] / grid), round(a[1] / grid))
    t = (round(b[0] / grid), round(b[1] / grid))
    cache = {}

    def free(n):
        if n not in cache:
            cache[n] = n in (s, t) or ok(*n)
        return cache[n]

    pq, best, prev = [(0.0, 0.0, s, (0, 0))], {(s, (0, 0)): 0.0}, {}
    while pq:
        _, cost, n, d = heapq.heappop(pq)
        if n == t:
            pts, k = [], (n, d)
            while k in prev:
                pts.append(k[0]); k = prev[k]
            pts.append(s)
            pts = [(i * grid, j * grid) for i, j in reversed(pts)]
            pts[0], pts[-1] = tuple(a), tuple(b)
            keep_pts = [pts[0]]
            for p, q, r in zip(pts[:-2], pts[1:-1], pts[2:]):
                if abs((q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])) > 1e-9:
                    keep_pts.append(q)
            return keep_pts + [pts[-1]]
        if cost > best.get((n, d), 1e18):
            continue
        for dn in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (n[0] + dn[0], n[1] + dn[1])
            if not (0 <= q[0] < nx and 0 <= q[1] < ny) or not free(q):
                continue
            c = cost + 1 + (turn_cost if d != (0, 0) and dn != d else 0)
            if c < best.get((q, dn), 1e18):
                best[(q, dn)] = c
                prev[(q, dn)] = (n, d)
                heapq.heappush(pq, (c + abs(q[0] - t[0]) + abs(q[1] - t[1]), c, q, dn))
    raise ValueError(f"no route from {a} to {b} at width {width} with clearance {clearance}")
