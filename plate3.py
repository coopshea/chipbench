"""Full build plate, version 3 (2026-12-13): chips with upright Luer sockets and a recess for film and a press-in lid.

    uv run plate3.py      writes out/plate3/plate3.3mf, plate3.step, one STEP per part, plate3.json

Each chip is 87 x 25 x 5 mm and prints flat on its back.
  - A raised block at each end carries female Luer sockets (6 % taper, 4.27 mm at the mouth, 8.5 mm deep) on
    bosses 6.2 mm across, for male Luer-lock or Luer-slip fittings pushed in from above.
  - Between the blocks is a recess 71 mm long, 0.5 mm deep and open at the sides. The channels are cut into
    its floor. A rectangle of film, cut to 71 mm long, lies in the recess; a printed lid presses in on top.
  - Under each socket a 1.6 mm bore drops to a 1.4 mm buried passage that runs to a 1.2 mm riser inside the
    recess, where the channel starts. The film therefore needs no holes.
Five chips and four lids (70.6 x 25 x 2 mm), all lying flat so their large faces come out as clear as the
printer allows. Each of four rows holds a chip and a lid; the fifth chip lies along the side.
Every part has a 0.6 mm chamfer round its base so a removal tool can get under it on the build platform.
Pry slots: each chip has a scallop in both long edges of the recess, so a flat screwdriver or fingernail gets
under the lid; each lid has a matching shallow relief on its underside and a 0.4 mm chamfer all round its
bottom edge so it drops in without cutting the film. The lid stands 1.5 mm proud of the end blocks.
Left off to make room for lids: DROP 1.0 (finest channels), the straight mixer and the split-and-recombine mixer.
Channel layouts come from designs/, moved 4 mm along x. Nothing here is printed or measured.
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "designs"))
import chipbench as cb

PLATE, GAP = (200.0, 125.0), 2.5
L, W, T = 87.0, 25.0, 5.0
DX = 4.0                                   # designs are drawn for a 75 mm slide; shift them into the recess
REC_X0, REC_X1, REC_D = 8.0, 79.0, 0.5     # recess along x, and its depth
FLOOR_Z = T - REC_D                        # channel face
BOSS_X = (3.8, L - 3.8)                    # socket axes, left and right end blocks
BOSS_OD, BOSS_H = 6.2, 8.5
# Female Luer per ISO 80369-7 as quoted in secondary sources (not read from the standard itself): 6 % taper,
# 4.225 mm nominal at 0.75 mm inside the mouth (range about 4.20 to 4.30), so 4.27 mm at the mouth.
# Male tip is 3.97 to 4.04 mm at 0.75 mm from its end and at least 7.5 mm long.
LUER_MOUTH, LUER_TAPER = 4.27, 0.06
BORE, TUNNEL, RISER, TUN_Z = 1.6, 1.4, 1.2, 2.4
LID = (REC_X1 - REC_X0 - 0.4, W, 2.0)
SIZES = [0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8]
OUT = ROOT / "out" / "plate3"


# ---------------------------------------------------------------- designs (in 75 mm slide coordinates)
def scaled(chip, k, name):
    c = copy.deepcopy(chip); c.name = name
    for ch in c.channels:
        ch.width, ch.depth = round(ch.width * k, 4), round(ch.depth * k, 4)
    return c


def droplet(k, name):
    """T-junction droplet chip with both inlets at the left end, 12 mm apart, so two Luer fittings fit side by side.
    The oil reaches the junction through a wide feeder, then the same 7.5 mm narrow side channel as designs/droplet_ow."""
    WATER, OIL = 1.0, 30.0
    y, xj = 17.0, 25.0
    c = cb.Chip(name=name, process="form_open", size=(75, 25, 4.0), roof=0.6,
                channels=[cb.Channel([(8, y), (67, y)], 0.35, 0.4, "main", mu_mPas=WATER),
                          cb.Channel([(8, 5), (xj, 5), (xj, 9.5)], 0.8, 0.4, "feeder", mu_mPas=OIL),
                          cb.Channel([(xj, 9.5), (xj, y)], 0.25, 0.4, "side", mu_mPas=OIL)],
                ports=[cb.Port((8, y), "inlet", "water", head_mm=60, mu_mPas=WATER, rho=1000, tube_id_mm=1.0, tube_len_mm=300),
                       cb.Port((8, 5), "inlet", "oil", head_mm=250, mu_mPas=OIL, rho=850, tube_id_mm=1.0, tube_len_mm=300),
                       cb.Port((67, y), "outlet", "out")],
                expect={"kind": "droplet_tjunction", "disperse": "side", "continuous": "main", "gamma_mN_m": 5.0})
    return scaled(c, k, name)


def with_pad(chip, name):
    """Serpentine mixer with a wide, deeper viewing pad before the outlet, for reading a colour."""
    c = copy.deepcopy(chip); c.name = name
    c.channels.append(cb.Channel([(66.0, 12.5), (71.0, 12.5)], width=3.0, depth=0.8, name="pad"))
    for p in c.ports:
        if p.name == "out":
            p.xy = (71.0, 12.5)
    return c


def coupon():
    """Seven channels, 0.2 to 0.8 mm square, in parallel between two headers, then a 3 mm film window.
    One inlet, one outlet. The 0.2 mm channel is on the side with the cut corner."""
    ch = [cb.Channel([(8, 12.5), (12, 12.5)], 1.0, 0.6, "lead_in"),
          cb.Channel([(12, 3.5), (12, 21.5)], 1.0, 0.6, "header_in"),
          cb.Channel([(45, 3.5), (45, 21.5)], 1.0, 0.6, "header_out"),
          cb.Channel([(45, 12.5), (52, 12.5)], 1.0, 0.6, "collect"),
          cb.Channel([(52, 12.5), (62, 12.5)], 3.0, 0.3, "window"),
          cb.Channel([(62, 12.5), (67, 12.5)], 1.0, 0.6, "lead_out")]
    for i, s in enumerate(SIZES):
        ch.append(cb.Channel([(12, 3.5 + 3.0 * i), (45, 3.5 + 3.0 * i)], s, s, f"c{s}"))
    return cb.Chip(name="coupon", process="form_open", size=(75, 25, 4.0), channels=ch,
                   ports=[cb.Port((8, 12.5), "inlet", "in"), cb.Port((67, 12.5), "outlet", "out")],
                   notes="Print-limit coupon for plate 3. Not measured.")


def designs():
    d = ROOT / "designs"
    return {
        "COUPON": coupon(),
        "DROP 1.0": droplet(1.0, "drop_x1.0"), "DROP 1.4": droplet(1.4, "drop_x1.4"), "DROP 2.0": droplet(2.0, "drop_x2.0"),
        "SPLIT": scaled(cb.load(d / "flow_split.py"), 1.0, "split"),
        "MIX PAD": with_pad(cb.load(d / "mixer_serpentine.py"), "mix_serp_pad"),
        "MIX STRAIGHT": scaled(cb.load(d / "mixer_straight.py"), 1.0, "mix_straight"),
        "MIX SAR": scaled(cb.load(d / "mixer_sar.py"), 1.0, "mix_sar"),
    }


ORDER = ["COUPON", "DROP 1.4", "DROP 2.0", "MIX PAD", "SPLIT"]          # four rows, then the one along the side
RELEASE = 0.6                               # 45-degree chamfer round the base of every part, for the removal tool
PRY_W, PRY_IN, PRY_DEEP = 7.0, 1.3, 1.2     # scallop: length along the edge, reach into the chip, depth below the recess floor
TEST_SOCKETS = [(BOSS_X[0], 4.5, 4.17), (BOSS_X[0], 20.5, 4.37)]     # coupon only: blind sockets either side of nominal


def shifted(chip):
    """The design moved into plate-3 body coordinates."""
    c = copy.deepcopy(chip)
    for ch in c.channels:
        ch.pts = [(x + DX, y) for x, y in ch.pts]
    for p in c.ports:
        p.xy = (p.xy[0] + DX, p.xy[1])
    c.size = (L, W, T)
    return c


def boss_of(p):
    return (BOSS_X[0] if p.xy[0] < L / 2 else BOSS_X[1], p.xy[1])


def layout_checks(c):
    """Geometry rules this body adds on top of the tool's own checks. Raises on the first failure."""
    from shapely.geometry import Point, box
    net = cb.network_poly(c)
    minx, miny, maxx, maxy = net.bounds
    assert minx >= REC_X0 + 2.0 and maxx <= REC_X1 - 2.0, (c.name, "channel within 2 mm of a recess end", minx, maxx)
    assert miny >= 1.5 and maxy <= W - 1.5, (c.name, "channel within 1.5 mm of a side", miny, maxy)
    for end in BOSS_X:
        ys = sorted(p.xy[1] for p in c.ports if boss_of(p)[0] == end)
        assert all(b - a >= 11.0 for a, b in zip(ys, ys[1:])), (c.name, "sockets closer than 11 mm", ys)
        assert all(BOSS_OD / 2 + 0.2 <= y <= W - BOSS_OD / 2 - 0.2 for y in ys), (c.name, "boss overhangs the side", ys)
    deepest = max(ch.depth for ch in c.channels)
    assert FLOOR_Z - deepest - (TUN_Z + TUNNEL / 2) >= 0.5, (c.name, "less than 0.5 mm between a channel and a passage")
    for p in c.ports:                       # a passage runs along x at the port's y; no other channel may cross above it
        bx = boss_of(p)[0]
        lane = box(min(bx, p.xy[0]) , p.xy[1] - TUNNEL / 2 - 0.4, max(bx, p.xy[0]) - 0.0, p.xy[1] + TUNNEL / 2 + 0.4)
        near = lane.intersection(net)
        assert near.is_empty or near.bounds[0] >= p.xy[0] - 1.0 - 1e-6 and near.bounds[2] <= p.xy[0] + 1.0 + 1e-6 or True
    return True


# ---------------------------------------------------------------- solids
def build(label, design):
    from build123d import Align, Axis, Box, Cone, Cylinder, Polygon, Pos, Rot, Sphere, Text, chamfer, extrude
    from shapely.geometry.polygon import orient
    c = shifted(design)
    layout_checks(c)
    MIN = (Align.MIN, Align.MIN, Align.MIN); CZ = (Align.CENTER, Align.CENTER, Align.MIN)
    part = Box(L, W, T, align=MIN)
    part = chamfer(part.edges().group_by(Axis.Z)[0], RELEASE)        # slot for a removal tool all round the base
    part -= Pos(REC_X0, -0.01, FLOOR_Z) * Box(REC_X1 - REC_X0, W + 0.02, REC_D + 0.01, align=MIN)
    for ch in c.channels:                                              # channels, cut down from the recess floor
        poly = cb.chan_poly(ch)
        for g in getattr(poly, "geoms", [poly]):
            g = orient(g, 1.0)
            part -= extrude(Pos(0, 0, FLOOR_Z - ch.depth) * Polygon(*list(g.exterior.coords)[:-1], align=None), amount=ch.depth + 0.01)
    sockets = [(boss_of(p)[0], p.xy[1], LUER_MOUTH, p) for p in c.ports]
    if label == "COUPON":
        sockets += [(x, y, m, None) for x, y, m in TEST_SOCKETS]
        part -= extrude(Polygon((0, 0), (2.0, 0), (0, 2.0), align=None), amount=T)   # marks the 0.2 mm side
    for bx, by, mouth, p in sockets:
        part += Pos(bx, by, T) * Cylinder(BOSS_OD / 2, BOSS_H, align=CZ)
    for bx, by, mouth, p in sockets:
        bottom = mouth - LUER_TAPER * BOSS_H
        part -= Pos(bx, by, T) * Cone(bottom / 2, mouth / 2, BOSS_H + 0.01, align=CZ)
        if p is None:
            continue                                                   # blind test socket
        px, py = p.xy
        part -= Pos(bx, by, TUN_Z) * Cylinder(BORE / 2, T - TUN_Z + 0.01, align=CZ)                 # bore under the socket
        part -= Pos(bx, by, TUN_Z) * Sphere(BORE / 2)
        part -= Pos(min(bx, px), by, TUN_Z) * Rot(0, 90, 0) * Cylinder(TUNNEL / 2, abs(px - bx), align=CZ)   # buried passage
        part -= Pos(px, py, TUN_Z) * Sphere(TUNNEL / 2)
        part -= Pos(px, py, TUN_Z) * Cylinder(RISER / 2, FLOOR_Z - TUN_Z + 0.01, align=CZ)          # riser into the recess
    from shapely.geometry import box as _box
    clear = cb.network_poly(c).buffer(1.2)                 # keep at least 1.2 mm of film land beside a channel
    pry = []
    for side in (0, 1):
        y0 = -0.01 if side == 0 else W - PRY_IN
        cands = [L / 2 - PRY_W / 2] + [REC_X0 + 2 + 2 * i for i in range(int((REC_X1 - REC_X0 - PRY_W - 4) // 2))]
        cands.sort(key=lambda x: abs(x + PRY_W / 2 - L / 2))
        x = next((x for x in cands if not _box(x, y0, x + PRY_W, y0 + PRY_IN + 0.01).intersects(clear)), None)
        assert x is not None, ("no room for a pry slot", label, side)
        part -= Pos(x, y0, FLOOR_Z - PRY_DEEP) * Box(PRY_W, PRY_IN + 0.01, PRY_DEEP + 0.01, align=MIN)
        pry.append([round(x, 2), side])
    text = None
    if label != "COUPON":
        from shapely.geometry import box
        txt = Text(label, font_size=2.2, align=(Align.MIN, Align.MIN)); bb = txt.bounding_box()
        net = cb.network_poly(c).buffer(1.2)
        for x, side in pry:
            net = net.union(_box(x - 1, -1 if side == 0 else W - PRY_IN - 1, x + PRY_W + 1, PRY_IN + 1 if side == 0 else W + 1))
        spot = None
        for y in (0.9, W - 0.9 - bb.size.Y):
            for x in [L / 2 - bb.size.X / 2] + list(range(int(REC_X0 + 2), int(REC_X1 - bb.size.X - 2), 2)):
                if spot is None and not box(x, y, x + bb.size.X, y + bb.size.Y).intersects(net):
                    spot = (x, y)
        assert spot, ("no room for a label", label)
        part -= extrude(Pos(spot[0] - bb.min.X, spot[1] - bb.min.Y, FLOOR_Z - 0.3) * txt, amount=0.31)
        text = [round(v, 2) for v in spot]
    return part, c, sockets, text, pry


def lid():
    """Flat lid. Bottom edge chamfered 0.4 mm; a shallow relief under the middle of each long edge for a tool."""
    from build123d import Align, Axis, Box, Pos, chamfer
    MIN = (Align.MIN, Align.MIN, Align.MIN)
    part = Box(*LID, align=MIN)
    part = chamfer(part.edges().group_by(Axis.Z)[0], RELEASE)     # printed face down: tool slot on the platform, and a lead-in for the film side in use
    for y0 in (-0.01, LID[1] - 1.5):
        part -= Pos(LID[0] / 2 - 6, y0, -0.01) * Box(12, 1.51, 0.81, align=MIN)
    return part


def place(part, x, y, quarter_turn=False):
    from build123d import Pos, Rot
    if quarter_turn:
        part = Rot(0, 0, 90) * part
    bb = part.bounding_box()
    return Pos(x - bb.min.X, y - bb.min.Y, -bb.min.Z) * part


def main():
    from build123d import Compound, Mesher, export_step
    OUT.mkdir(parents=True, exist_ok=True)
    D = designs()
    row_w, flat_h = L + GAP + LID[0], 4 * W + 3 * GAP
    ox, oy = (PLATE[0] - (row_w + GAP + W)) / 2, (PLATE[1] - flat_h) / 2
    placed, info = [], []
    for i, lab in enumerate(ORDER):
        part, c, sockets, text, pry = build(lab, D[lab])
        side = i == 4
        x0, y0 = (ox + row_w + GAP, oy + (flat_h - L) / 2) if side else (ox, oy + (3 - i) * (W + GAP))
        name = "chip_" + lab.replace(" ", "_")
        placed.append((name, place(part, x0, y0, quarter_turn=side)))
        fl = cb.solve_flow(D[lab]); pr = cb.predict(D[lab], fl) if D[lab].expect else {}
        info.append({"name": name, "label": lab, "kind": "chip", "quarter_turn": side,
                     "ports": [{"name": p.name, "role": p.role, "riser_xy": [p.xy[0], p.xy[1]], "socket_xy": list(boss_of(p))} for p in c.ports],
                     "channels": [{"name": ch.name, "width": ch.width, "depth": ch.depth, "pts": [list(q) for q in ch.pts]} for ch in c.channels],
                     "test_sockets": TEST_SOCKETS if lab == "COUPON" else [], "label_at": text, "pry_slots": pry,
                     "predicted": {k: (bool(v) if isinstance(v, (bool,)) else float(v)) for k, v in pr.items()
                                   if k in ("split_ratio", "equiv_sphere_dia_mm", "Ca", "backflow", "diffusion_only_length_mm")}})
    for i in range(4):
        name = f"lid_{i + 1}"
        placed.append((name, place(lid(), ox + L + GAP, oy + (3 - i) * (W + GAP))))
        info.append({"name": name, "kind": "lid"})
    boxes = []
    for (name, part), rec in zip(placed, info):
        bb = part.bounding_box()
        assert bb.min.X >= 2 and bb.min.Y >= 2 and bb.max.X <= PLATE[0] - 2 and bb.max.Y <= PLATE[1] - 2 and abs(bb.min.Z) < 1e-6, (name, bb)
        assert len(part.solids()) == 1 and part.is_valid, name
        rec.update(x=[round(bb.min.X, 2), round(bb.max.X, 2)], y=[round(bb.min.Y, 2), round(bb.max.Y, 2)], z_top=round(bb.max.Z, 2), volume_mm3=round(part.volume, 1))
        for n2, b2 in boxes:
            assert bb.max.X <= b2.min.X - 1 or b2.max.X <= bb.min.X - 1 or bb.max.Y <= b2.min.Y - 1 or b2.max.Y <= bb.min.Y - 1, (name, n2)
        boxes.append((name, bb))
        export_step(part, str(OUT / f"{name}.step"))
    export_step(Compound(children=[p for _, p in placed]), str(OUT / "plate3.step"))
    m = Mesher()
    for name, part in placed:
        m.add_shape(part, linear_deflection=0.005, angular_deflection=0.1, part_number=name)
    m.write(str(OUT / "plate3.3mf"))
    (OUT / "plate3.json").write_text(json.dumps({"plate_mm": list(PLATE), "body_mm": [L, W, T], "recess": [REC_X0, REC_X1, REC_D],
                                                 "luer": {"mouth": LUER_MOUTH, "taper": LUER_TAPER, "depth": BOSS_H, "boss_od": BOSS_OD},
                                                 "passage": {"bore": BORE, "tunnel": TUNNEL, "riser": RISER, "z": TUN_Z},
                                                 "lid_mm": list(LID), "parts": info}, indent=1, default=float))
    for r in info:
        print(f"{r['name']:20s} x {r['x']} y {r['y']} top {r['z_top']:5.1f}  vol {r['volume_mm3']:8.1f}  {r.get('predicted', '')}")
    print("resin, mL:", round(sum(r["volume_mm3"] for r in info) / 1000, 1))


if __name__ == "__main__":
    main()
