"""chipbench: describe a microfluidic chip as data, check it against a process, predict flows, export.

A design is a Python file with a `chip()` function that returns a `Chip`.

    uv run chipbench.py check designs/ref_tjunction.py

writes out/<name>/ with report.json, layout.png, chip.stl, chip.step.

Units: mm for geometry, uL/min for flow, mPa.s for viscosity, mN/m for interfacial tension.
Origin is one corner of the chip body. X along the length, Y along the width, Z up (top face z = T).

Processes (limits live in process.yaml):
  form_enclosed  resin print, channels buried under a roof, ports are holes from the top face
  form_open      resin print, channels open on the top face, sealed with film, ports are through-holes
  cnc_open       milled, channels open on the top face, sealed with film, ports are through-holes
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np
import yaml
from shapely.geometry import LineString, Point, Polygon as SPoly, box
from shapely.ops import unary_union

HERE = Path(__file__).parent
PROCESS = yaml.safe_load((HERE / "process.yaml").read_text())
G = 9.81


@dataclass
class Channel:
    pts: list            # centerline [(x, y), ...]
    width: float
    depth: float
    name: str = ""
    mu_mPas: float = 1.0  # viscosity of the fluid that fills this channel in use
    extra_depth: float = 0.0  # cut this much deeper than `depth` (floor grooves)


@dataclass
class Port:
    xy: tuple
    role: str            # "inlet" or "outlet"
    name: str
    dia: float = 1.6
    flow_ul_min: float | None = None   # drive by syringe pump
    head_mm: float | None = None       # or by a reservoir this high above the outlet
    mu_mPas: float = 1.0
    rho: float = 1000.0
    tube_id_mm: float | None = None
    tube_len_mm: float | None = None


@dataclass
class Chip:
    name: str
    process: str
    size: tuple                     # (L, W, T)
    channels: list = field(default_factory=list)
    ports: list = field(default_factory=list)
    roof: float = 0.6               # form_enclosed only: material above the channel
    expect: dict = field(default_factory=dict)  # what the chip is meant to do, see predict()
    notes: str = ""


# ---------- 2D geometry ----------

def chan_poly(c: Channel):
    return LineString(c.pts).buffer(c.width / 2, cap_style="flat", join_style="round", quad_segs=6)


def network_poly(chip: Chip):
    return unary_union([chan_poly(c) for c in chip.channels] +
                       [Point(p.xy).buffer(p.dia / 2) for p in chip.ports])


# ---------- graph ----------

def _proj(p, a, b):
    a, b, p = map(np.asarray, (a, b, p))
    ab = b - a
    L2 = float(ab @ ab)
    t = 0.0 if L2 == 0 else float((p - a) @ ab) / L2
    tc = min(1.0, max(0.0, t))
    x = a + tc * ab
    return tc, x, float(np.linalg.norm(p - x))


def build_graph(chip: Chip):
    """Split centerlines where channels or ports meet them. Returns nodes, edges, port->node."""
    raw = []  # (a, b, channel index)
    for ci, c in enumerate(chip.channels):
        for a, b in zip(c.pts[:-1], c.pts[1:]):
            raw.append((tuple(map(float, a)), tuple(map(float, b)), ci))

    splits = {i: [] for i in range(len(raw))}
    merges = []  # (point, point) that are the same node
    probes = []
    for ci, c in enumerate(chip.channels):
        probes += [(tuple(map(float, c.pts[0])), ci), (tuple(map(float, c.pts[-1])), ci)]
    for p in chip.ports:
        probes.append((tuple(map(float, p.xy)), -1))
    for i, (a, b, ci) in enumerate(raw):
        w = chip.channels[ci].width
        L = math.dist(a, b)
        for pt, pci in probes:
            if pci == ci:
                continue
            t, x, d = _proj(pt, a, b)
            if d <= w / 2 + 1e-6:
                x = tuple(x)
                if 1e-6 < t * L < L - 1e-6:
                    splits[i].append((t, x))
                merges.append((pt, x))
    # proper crossings between different channels
    for i in range(len(raw)):
        for j in range(i + 1, len(raw)):
            if raw[i][2] == raw[j][2]:
                continue
            inter = LineString(raw[i][:2]).intersection(LineString(raw[j][:2]))
            if inter.geom_type == "Point":
                x = (inter.x, inter.y)
                for k in (i, j):
                    t, _, _ = _proj(x, raw[k][0], raw[k][1])
                    L = math.dist(raw[k][0], raw[k][1])
                    if 1e-6 < t * L < L - 1e-6:
                        splits[k].append((t, x))

    pts, parent = [], []

    def node(p):
        for k, q in enumerate(pts):
            if math.dist(p, q) < 1e-5:
                return k
        pts.append(p)
        parent.append(len(pts) - 1)
        return len(pts) - 1

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    edges = []
    for i, (a, b, ci) in enumerate(raw):
        chain = [a] + [x for _, x in sorted(splits[i])] + [b]
        for u, v in zip(chain[:-1], chain[1:]):
            if math.dist(u, v) > 1e-6:
                edges.append([node(u), node(v), ci, math.dist(u, v)])
    for p, x in merges:
        parent[find(node(p))] = find(node(x))
    edges = [[find(u), find(v), ci, L] for u, v, ci, L in edges if find(u) != find(v)]
    port_node = {}
    for p in chip.ports:
        k = min(range(len(pts)), key=lambda k: math.dist(pts[k], p.xy)) if pts else None
        ok = k is not None and math.dist(pts[k], p.xy) <= p.dia / 2 + max(c.width for c in chip.channels) / 2
        port_node[p.name] = find(k) if ok else None
    return pts, edges, port_node


def components(edges, nodes):
    adj = {n: set() for n in nodes}
    for u, v, *_ in edges:
        adj[u].add(v)
        adj[v].add(u)
    seen, comps = set(), []
    for n in nodes:
        if n in seen:
            continue
        stack, comp = [n], set()
        while stack:
            k = stack.pop()
            if k in comp:
                continue
            comp.add(k)
            stack += adj[k] - comp
        seen |= comp
        comps.append(comp)
    return comps


# ---------- checks ----------

def check(chip: Chip):
    P = PROCESS[chip.process]
    L, W, T = chip.size
    out = []

    def add(name, ok, detail):
        out.append({"check": name, "pass": bool(ok), "detail": detail})

    tools = P.get("tools")
    for c in chip.channels:
        tag = c.name or f"channel@{c.pts[0]}"
        add(f"width {tag}", c.width >= P["min_width"] - 1e-9, f"{c.width} mm, limit {P['min_width']}")
        add(f"depth {tag}", c.depth >= P["min_depth"] - 1e-9, f"{c.depth} mm, limit {P['min_depth']}")
        add(f"aspect {tag}", c.depth / c.width <= P["max_aspect"] + 1e-9,
            f"depth/width {c.depth / c.width:.2f}, limit {P['max_aspect']}")
        if tools:
            fit = [t for t in tools if t["dia"] <= c.width + 1e-9]
            best = max(fit, key=lambda t: t["dia"]) if fit else None
            total = c.depth + c.extra_depth
            add(f"tool {tag}", best is not None and any(t["flute"] >= total for t in fit),
                f"needs a cutter <= {c.width} mm with flute >= {total} mm; "
                f"largest that fits: {best['id'] if best else 'none'}")
            if best and not any(abs(c.width - t["dia"]) < 1e-6 or c.width >= 1.2 * t["dia"] for t in fit):
                add(f"toolpath {tag}", False, f"{c.width} mm is between one pass and a clean two-pass slot "
                                              f"for the {best['dia']} mm cutter")

    net = network_poly(chip)
    margin = P["edge_margin"]
    add("inside body", box(margin, margin, L - margin, W - margin).contains(net),
        f"network bounds {tuple(round(v, 2) for v in net.bounds)}, body {L} x {W}, margin {margin}")

    if chip.process == "form_enclosed":
        deepest = max(c.depth + c.extra_depth for c in chip.channels)
        add("roof", chip.roof >= P["min_roof"], f"{chip.roof} mm, limit {P['min_roof']}")
        add("floor", T - chip.roof - deepest >= P["min_floor"],
            f"{T - chip.roof - deepest:.2f} mm under the deepest channel, limit {P['min_floor']}")
        for c in chip.channels:
            Lc = LineString(c.pts).length
            lim = P["max_len_over_width"] * min(c.width, c.depth)
            add(f"drain {c.name}", Lc <= lim, f"{Lc:.1f} mm long, heuristic limit {lim:.0f} mm for resin to wash out")
    else:
        deepest = max(c.depth + c.extra_depth for c in chip.channels)
        add("floor", T - deepest >= P["min_floor"], f"{T - deepest:.2f} mm, limit {P['min_floor']}")

    for p in chip.ports:
        add(f"port dia {p.name}", any(abs(p.dia - d) < 1e-6 for d in P["port_dias"]),
            f"{p.dia} mm, allowed {P['port_dias']}")
    for i, p in enumerate(chip.ports):
        for q in chip.ports[i + 1:]:
            gap = math.dist(p.xy, q.xy)
            add(f"port spacing {p.name}/{q.name}", gap >= P["min_port_pitch"], f"{gap:.1f} mm, limit {P['min_port_pitch']}")

    # walls between channels that are not meant to touch
    polys = [chan_poly(c) for c in chip.channels]
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            if polys[i].intersects(polys[j]):
                continue
            d = polys[i].distance(polys[j])
            if d < P["min_wall"]:
                add(f"wall {chip.channels[i].name}/{chip.channels[j].name}", False, f"{d:.2f} mm, limit {P['min_wall']}")
    for c in chip.channels:  # a channel folding back on itself
        segs = list(zip(c.pts[:-1], c.pts[1:]))
        cum = np.cumsum([0] + [math.dist(a, b) for a, b in segs])
        worst = None
        for i in range(len(segs)):
            for j in range(i + 2, len(segs)):
                if cum[j] - cum[i + 1] < 3 * c.width:
                    continue
                d = LineString(segs[i]).distance(LineString(segs[j])) - c.width
                if worst is None or d < worst:
                    worst = d
        if worst is not None:
            add(f"self wall {c.name}", worst >= P["min_wall"], f"{worst:.2f} mm between passes, limit {P['min_wall']}")

    pts, edges, port_node = build_graph(chip)
    for p in chip.ports:
        add(f"port on channel {p.name}", port_node[p.name] is not None, "port centre must sit on a channel")
    nodes = {n for e in edges for n in e[:2]}
    for comp in components(edges, nodes):
        roles = {p.role for p in chip.ports if port_node[p.name] in comp}
        add("each network has inlet and outlet", roles >= {"inlet", "outlet"},
            f"network of {len(comp)} nodes has {sorted(roles) or 'no ports'}")
    return out


# ---------- flow ----------

def rect_resistance(w_mm, h_mm, L_mm, mu_mPas):
    """Pa.s/m^3 for laminar flow in a rectangular channel (Bruus, valid for h <= w)."""
    w, h = max(w_mm, h_mm) * 1e-3, min(w_mm, h_mm) * 1e-3
    return 12 * mu_mPas * 1e-3 * L_mm * 1e-3 / (w * h ** 3 * (1 - 0.63 * h / w))


def solve_flow(chip: Chip):
    pts, edges, port_node = build_graph(chip)
    nodes = sorted({n for e in edges for n in e[:2]})
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    res = [rect_resistance(chip.channels[ci].width, chip.channels[ci].depth, L, chip.channels[ci].mu_mPas)
           for _, _, ci, L in edges]
    ends = [(idx[u], idx[v]) for u, v, *_ in edges]
    fixed, inject = {}, np.zeros(n)
    for p in chip.ports:
        k = port_node[p.name]
        if k is None:
            continue
        k = idx[k]
        r_tube = 0.0
        if p.tube_id_mm and p.tube_len_mm:
            r_tube = 128 * p.mu_mPas * 1e-3 * p.tube_len_mm * 1e-3 / (math.pi * (p.tube_id_mm * 1e-3) ** 4)
        if p.flow_ul_min is not None:
            inject[k] += p.flow_ul_min * 1e-9 / 60
        else:
            pressure = p.rho * G * (p.head_mm or 0.0) * 1e-3
            if r_tube > 0:  # extra node behind the tube
                ends.append((n, k))
                res.append(r_tube)
                inject = np.append(inject, 0.0)
                fixed[n] = pressure
                n += 1
            else:
                fixed[k] = pressure
    A = np.zeros((n, n))
    for (u, v), r in zip(ends, res):
        g = 1 / r
        A[u, u] += g; A[v, v] += g; A[u, v] -= g; A[v, u] -= g
    free = [i for i in range(n) if i not in fixed]
    pvec = np.zeros(n)
    for i, v in fixed.items():
        pvec[i] = v
    if free:
        rhs = inject[free] - A[np.ix_(free, list(fixed))] @ np.array([fixed[i] for i in fixed]) if fixed else inject[free]
        try:
            pvec[free] = np.linalg.solve(A[np.ix_(free, free)], rhs)
        except np.linalg.LinAlgError:
            return None
    flows = []
    for (u, v, ci, L), (iu, iv), r in zip(edges, ends, res):
        c = chip.channels[ci]
        q = (pvec[iu] - pvec[iv]) / r  # m^3/s, positive u->v
        area = c.width * c.depth * 1e-6
        dh = 2 * c.width * c.depth / (c.width + c.depth) * 1e-3
        vel = abs(q) / area
        flows.append({"channel": c.name, "from": pts[u], "to": pts[v] if q >= 0 else pts[u], "len_mm": round(L, 3),
                      "q_ul_min": q * 1e9 * 60, "v_mm_s": vel * 1e3,
                      "Re": 1000 * vel * dh / (c.mu_mPas * 1e-3), "dp_Pa": abs(pvec[iu] - pvec[iv])})
    return flows


def channel_q(flows, name, pick=max):
    """Flow magnitude in a channel. A channel that runs through a junction carries different flows on
    each side: pick=min gives the upstream (feed) side, pick=max the downstream side."""
    qs = [abs(f["q_ul_min"]) for f in flows if f["channel"] == name]
    return pick(qs) if qs else None


def predict(chip: Chip, flows):
    e, out = chip.expect, {}
    if not e or flows is None:
        return out
    by = {c.name: c for c in chip.channels}
    kind = e.get("kind")
    if kind == "droplet_tjunction":
        d, c = by[e["disperse"]], by[e["continuous"]]
        qd, qc = channel_q(flows, d.name, min), channel_q(flows, c.name, min)
        # channels are listed inlet-first, so a negative flow means liquid is pushed back up that inlet
        first = lambda name: next(f["q_ul_min"] for f in flows if f["channel"] == name)
        backflow = first(d.name) < 0 or first(c.name) < 0
        gamma = e.get("gamma_mN_m", 5.0)
        uc = qc * 1e-9 / 60 / (c.width * c.depth * 1e-6)
        ca = c.mu_mPas * 1e-3 * uc / (gamma * 1e-3)
        alpha = e.get("alpha", 1.0)
        plug = c.width * (1 + alpha * qd / qc)
        out = {"kind": kind, "Qd_ul_min": qd, "Qc_ul_min": qc, "Ca": ca, "backflow": bool(backflow),
               "regime": "squeezing (plug length set by flow ratio)" if ca < 0.01 else
                         "dripping (shear sets size; the plug formula is not valid)",
               "plug_length_mm": plug, "plug_volume_ul": plug * c.width * c.depth,
               "equiv_sphere_dia_mm": (6 * plug * c.width * c.depth / math.pi) ** (1 / 3),
               "drops_per_s": qd / 60 / (plug * c.width * c.depth),
               "basis": "Garstecki 2006: L/w = 1 + alpha*Qd/Qc, alpha about 1, interfacial tension assumed"}
    elif kind == "flow_focus":
        core, sheath, o = by[e["core"]], [by[s] for s in e["sheath"]], by[e["outlet"]]
        qcore = channel_q(flows, core.name, min)
        qs = sum(channel_q(flows, s.name, min) for s in sheath)
        frac = qcore / (qcore + qs)
        out = {"kind": kind, "Qcore_ul_min": qcore, "Qsheath_ul_min": qs,
               "core_width_mm_plug_flow": frac * o.width,
               "core_width_mm_parabolic": frac * o.width / 1.5,
               "basis": "mass conservation; real width lies between the plug-flow and centre-line estimates "
                        "for equal viscosities"}
    elif kind == "mixer":
        ch = by[e["channel"]]
        q = channel_q(flows, ch.name)
        u = q * 1e-9 / 60 / (ch.width * ch.depth * 1e-6)
        D = e.get("D_m2_s", 5e-10)
        Lmix = u * (ch.width * 1e-3) ** 2 / D
        out = {"kind": kind, "Pe": u * ch.width * 1e-3 / D, "diffusion_only_length_mm": Lmix * 1e3,
               "channel_length_mm": LineString(ch.pts).length,
               "basis": "length for diffusion alone across the full width, L = U w^2 / D; "
                        "a mixer that works reaches uniform colour in far less"}
    elif kind == "flow_split":
        # one inlet feeding several outlet branches; reports the flow in each branch and the ratio first/last
        qs = {n: channel_q(flows, n) for n in e["branches"]}
        names = list(qs)
        out = {"kind": kind, "branch_ul_min": qs, "split_ratio": qs[names[0]] / qs[names[-1]],
               "target_ratio": e.get("target_ratio"), "total_ul_min": sum(qs.values()),
               "basis": "laminar resistance network; equal cross-sections, so the split is set by branch length. "
                        "Bends and port losses are not modelled"}
    return out


# ---------- solid ----------

def build_solid(chip: Chip):
    from build123d import Align, Box, Cylinder, Polygon, Pos, extrude

    L, W, T = chip.size
    part = Box(L, W, T, align=(Align.MIN, Align.MIN, Align.MIN))
    top = T - chip.roof if chip.process == "form_enclosed" else T

    def prism(poly, z0, h):
        solids = []
        from shapely.geometry.polygon import orient
        for g in getattr(poly, "geoms", [poly]):
            # shapely buffers come out clockwise; build123d then extrudes DOWNWARD and buries the channel.
            # Force counter-clockwise so the cut runs from z0 up to z0 + h. (Bug found 2026-12-13.)
            g = orient(g, 1.0)
            sk = Polygon(*list(g.exterior.coords)[:-1], align=None)
            for hole in g.interiors:
                sk -= Polygon(*list(hole.coords)[:-1], align=None)
            solids.append(extrude(Pos(0, 0, z0) * sk, amount=h))
        return solids

    void = []
    for c in chip.channels:
        d = c.depth + c.extra_depth
        void += prism(chan_poly(c), top - d, d + (0 if chip.process == "form_enclosed" else 0.01))
    deepest = max(c.depth for c in chip.channels)
    for p in chip.ports:
        if chip.process == "form_enclosed":
            h = T - (top - deepest)
            void.append(Pos(p.xy[0], p.xy[1], top - deepest) *
                        Cylinder(p.dia / 2, h + 0.01, align=(Align.CENTER, Align.CENTER, Align.MIN)))
        else:
            void.append(Pos(p.xy[0], p.xy[1], -0.01) *
                        Cylinder(p.dia / 2, T + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN)))
    for v in void:
        part -= v
    return part


def render(chip: Chip, flows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    L, W, _ = chip.size
    fig, ax = plt.subplots(figsize=(11, max(2.5, 11 * W / L + 0.8)))
    ax.add_patch(plt.Rectangle((0, 0), L, W, fc="#f4f1ea", ec="#333", lw=1))
    for c in chip.channels:
        for g in getattr(chan_poly(c), "geoms", [chan_poly(c)]):
            ax.fill(*g.exterior.xy, fc="#2a78b8", ec="none", alpha=0.85)
        ax.annotate(f"{c.name}  {c.width}w x {c.depth}d", c.pts[0], fontsize=6.5, color="#123",
                    xytext=(2, 3), textcoords="offset points")
    for p in chip.ports:
        ax.add_patch(plt.Circle(p.xy, p.dia / 2, fc="#d9534f" if p.role == "inlet" else "#3a9d5d", ec="k", lw=0.5))
        ax.annotate(p.name, p.xy, fontsize=7, xytext=(0, -11), textcoords="offset points", ha="center")
    ax.plot([1, 6], [W + 0.6, W + 0.6], "k", lw=2)
    ax.text(3.5, W + 0.9, "5 mm", ha="center", fontsize=7)
    ax.set_xlim(-1, L + 1); ax.set_ylim(-1, W + 2.2); ax.set_aspect("equal"); ax.axis("off")
    ax.set_title(f"{chip.name}  ({chip.process}, {L} x {W} x {chip.size[2]} mm)", fontsize=9)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


# ---------- CLI ----------

def load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.chip()


def run(path, export=True):
    chip = load(path)
    out = HERE / "out" / chip.name
    out.mkdir(parents=True, exist_ok=True)
    checks = check(chip)
    flows = solve_flow(chip)
    report = {"name": chip.name, "process": chip.process, "size": chip.size, "notes": chip.notes,
              "limits": PROCESS[chip.process], "checks": checks,
              "passed": all(c["pass"] for c in checks), "flows": flows, "prediction": predict(chip, flows)}
    render(chip, flows, out / "layout.png")
    if export:
        from build123d import export_step, export_stl
        part = build_solid(chip)
        L, W, T = chip.size
        report["solid"] = {"valid": bool(part.is_valid), "solids": len(part.solids()),
                           "void_ul": round(L * W * T - part.volume, 2)}
        report["passed"] = report["passed"] and part.is_valid and len(part.solids()) == 1
        export_stl(part, str(out / "chip.stl"), tolerance=0.01, angular_tolerance=0.1)
        export_step(part, str(out / "chip.step"))
    (out / "chip.json").write_text(json.dumps(chip_json(chip, flows, report["prediction"]), default=float))
    (out / "report.json").write_text(json.dumps(report, indent=1, default=float))
    return report, out


def chip_json(chip: Chip, flows=None, prediction=None):
    """Plain data for viewers: body size, process, every channel's centre-line with width and depth, ports, flows."""
    return {"name": chip.name, "process": chip.process, "size": list(chip.size), "roof": chip.roof, "notes": chip.notes,
            "channels": [{"name": c.name, "pts": [list(map(float, p)) for p in c.pts], "width": c.width, "depth": c.depth,
                          "extra_depth": c.extra_depth, "mu_mPas": c.mu_mPas, "layer": getattr(c, "layer", "top")} for c in chip.channels],
            "ports": [{"name": p.name, "role": p.role, "xy": list(map(float, p.xy)), "dia": p.dia, "head_mm": p.head_mm,
                       "flow_ul_min": p.flow_ul_min} for p in chip.ports],
            "vias": [list(map(float, v)) for v in getattr(chip, "vias", [])],
            "flows": flows, "prediction": prediction, "expect": chip.expect}


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "check":
        sys.exit("usage: chipbench.py check <design.py> [more.py ...] [--no-export]")
    export = "--no-export" not in sys.argv
    for path in [a for a in sys.argv[2:] if not a.startswith("--")]:
        rep, out = run(path, export)
        fails = [c for c in rep["checks"] if not c["pass"]]
        print(f"\n{rep['name']}: {'PASS' if rep['passed'] else 'FAIL'}  "
              f"({len(rep['checks']) - len(fails)}/{len(rep['checks'])} checks)  -> {out.relative_to(HERE)}")
        for c in fails:
            print(f"  FAIL {c['check']}: {c['detail']}")
        if "solid" in rep:
            print(f"  solid: {rep['solid']}")
        if rep["flows"]:
            seen = {}
            for f in rep["flows"]:
                if abs(f["q_ul_min"]) > abs(seen.get(f["channel"], {"q_ul_min": 0})["q_ul_min"]):
                    seen[f["channel"]] = f
            for name, f in seen.items():
                print(f"  {name:14s} {abs(f['q_ul_min']):9.1f} uL/min  {f['v_mm_s']:7.2f} mm/s  Re {f['Re']:.2f}")
        for k, v in rep["prediction"].items():
            print(f"  {k}: {v:.4g}" if isinstance(v, float) else f"  {k}: {v}")


if __name__ == "__main__":
    main()
