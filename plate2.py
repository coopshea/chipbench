"""Full build plate, 2026-12-13: fourteen chips for one Form 4 print (200 x 125 mm).

    uv run plate2.py      writes out/plate2/plate2.3mf, plate2.step, one STEP per chip, plate2.png, plate2.json

Eight chips lie flat, channel face up (the layout I expect to work). Six more stand on a long edge, as a hedge
on print orientation, because there is no time for a second print. Every chip is 75 x 25 x 4 mm with open
channels on one face, to be sealed with film.

Ports are through-holes with a 2.0 x 0.5 mm counterbore on the back: a needle can enter from the back with the
film left whole, or from the front through the film with a strip of film closing the back. Port bore is 1.4 mm
on the flat chips and 1.5 mm on the standing ones (18G needle is 1.27 mm). Each chip has its name engraved.
Channel sizes are the designs' own times the factor in the name. Nothing here is printed or measured.
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "designs"))
import chipbench as cb
import coupon_v2

PLATE, GAP, T = (200.0, 125.0), 2.5, 4.0
CBORE = (2.0, 0.5)
OUT = ROOT / "out" / "plate2"


def scaled(chip, k, name):
    c = copy.deepcopy(chip); c.name = name
    for ch in c.channels:
        ch.width, ch.depth = round(ch.width * k, 4), round(ch.depth * k, 4)
    return c


def with_pad(chip, name):
    """Serpentine mixer with a wide, deeper viewing pad before the outlet, for reading a colour."""
    c = copy.deepcopy(chip); c.name = name
    c.channels.append(cb.Channel([(66.0, 12.5), (70.0, 12.5)], width=3.0, depth=0.8, name="pad"))
    for p in c.ports:
        if p.name == "out":
            p.xy = (70.0, 12.5)
    return c


def designs():
    d = ROOT / "designs"
    dr, fs = cb.load(d / "droplet_ow.py"), cb.load(d / "flow_split.py")
    serp = cb.load(d / "mixer_serpentine.py")
    return {
        "COUPON": None,
        "DROP 1.0": scaled(dr, 1.0, "drop_x1.0"), "DROP 1.4": scaled(dr, 1.4, "drop_x1.4"), "DROP 2.0": scaled(dr, 2.0, "drop_x2.0"),
        "SPLIT": scaled(fs, 1.0, "split"), "MIX PAD": with_pad(serp, "mix_serp_pad"),
        "MIX STRAIGHT": scaled(cb.load(d / "mixer_straight.py"), 1.0, "mix_straight"),
        "MIX SAR": scaled(cb.load(d / "mixer_sar.py"), 1.0, "mix_sar"),
    }


FLAT = ["COUPON", "DROP 1.0", "DROP 1.4", "DROP 2.0", "SPLIT", "MIX PAD", "MIX STRAIGHT", "MIX SAR"]
EDGE = ["COUPON", "DROP 1.4", "DROP 2.0", "SPLIT", "MIX PAD", "DROP 1.0"]


def label_spot(chip, w, h):
    """Lower-left corner for a w x h label that stays 1.2 mm clear of every channel and port and 0.8 mm inside the body."""
    from shapely.geometry import box
    net = cb.network_poly(chip).buffer(1.2)
    L, W, _ = chip.size
    for y in (0.9, W - 0.9 - h):
        for x in [L / 2 - w / 2] + [x0 for x0 in range(4, int(L - w - 3), 2)]:
            if not box(x, y, x + w, y + h).intersects(net):
                return x, y
    raise RuntimeError(f"no room for a label on {chip.name}")


def build(label, chip, port_dia):
    """One chip solid, origin at a corner, channel face at z = T."""
    from build123d import Align, Cylinder, Pos, Text, extrude
    if chip is None:
        part = coupon_v2.solid()
        holes = [(p.xy[0], p.xy[1]) for p in coupon_v2.chip().ports] + [(x, y) for x, y, _ in coupon_v2.fit_holes()]
        text = None
    else:
        chip = copy.deepcopy(chip)
        for p in chip.ports:
            p.dia = port_dia
        part = cb.build_solid(chip)
        holes = [tuple(p.xy) for p in chip.ports]
        txt = Text(label, font_size=2.2, align=(Align.MIN, Align.MIN))
        bb = txt.bounding_box()
        x, y = label_spot(chip, bb.size.X, bb.size.Y)
        part -= extrude(Pos(x - bb.min.X, y - bb.min.Y, T - 0.3) * txt, amount=0.31)
        text = (round(x, 2), round(y, 2), round(bb.size.X, 2), round(bb.size.Y, 2))
    for x, y in holes:                                        # counterbore on the back face
        part -= Pos(x, y, -0.01) * Cylinder(CBORE[0] / 2, CBORE[1] + 0.01, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return part, chip, text


def place(part, x, y, standing):
    from build123d import Pos, Rot
    if standing:                                              # long edge down, length along plate y
        part = Rot(0, 0, 90) * (Rot(90, 0, 0) * part)
    bb = part.bounding_box()
    return Pos(x - bb.min.X, y - bb.min.Y, -bb.min.Z) * part


def main():
    from build123d import Compound, Mesher, export_step
    OUT.mkdir(parents=True, exist_ok=True)
    D = designs()
    flat_w, flat_h = 2 * 75 + GAP, 4 * 25 + 3 * GAP
    edge_w = len(EDGE) * T + (len(EDGE) - 1) * GAP
    ox, oy = (PLATE[0] - (flat_w + GAP + edge_w)) / 2, (PLATE[1] - flat_h) / 2
    placed, info = [], []
    for i, lab in enumerate(FLAT):
        col, row = divmod(i, 4)
        part, chip, text = build(lab, D[lab], 1.4)
        placed.append((f"flat_{lab.replace(' ', '_')}", place(part, ox + col * (75 + GAP), oy + (3 - row) * (25 + GAP), False)))
        info.append({"name": placed[-1][0], "label": lab, "standing": False, "port_bore": 1.4 if chip else "1.3 + fit ladder", "label_at": text})
    for i, lab in enumerate(EDGE):
        part, chip, text = build(lab, D[lab], 1.5)
        placed.append((f"edge_{lab.replace(' ', '_')}", place(part, ox + flat_w + GAP + i * (T + GAP), oy + (flat_h - 75) / 2, True)))
        info.append({"name": placed[-1][0], "label": lab, "standing": True, "port_bore": 1.5 if chip else "1.3 + fit ladder", "label_at": text})
    boxes = []
    for (name, part), rec in zip(placed, info):
        bb = part.bounding_box()
        assert bb.min.X >= 2 and bb.min.Y >= 2 and bb.max.X <= PLATE[0] - 2 and bb.max.Y <= PLATE[1] - 2 and abs(bb.min.Z) < 1e-6, name
        assert len(part.solids()) == 1 and part.is_valid, name
        rec.update(x=[round(bb.min.X, 2), round(bb.max.X, 2)], y=[round(bb.min.Y, 2), round(bb.max.Y, 2)], z_top=round(bb.max.Z, 2),
                   volume_mm3=round(part.volume, 1))
        for n2, b2 in boxes:
            assert bb.max.X <= b2.min.X - 1 or b2.max.X <= bb.min.X - 1 or bb.max.Y <= b2.min.Y - 1 or b2.max.Y <= bb.min.Y - 1, (name, n2)
        boxes.append((name, bb))
        export_step(part, str(OUT / f"{name}.step"))
    export_step(Compound(children=[p for _, p in placed]), str(OUT / "plate2.step"))
    m = Mesher()
    for name, part in placed:
        m.add_shape(part, linear_deflection=0.005, angular_deflection=0.1, part_number=name)
    m.write(str(OUT / "plate2.3mf"))
    (OUT / "plate2.json").write_text(json.dumps({"plate_mm": list(PLATE), "gap_mm": GAP, "chips": info}, indent=1))
    for r in info:
        print(f"{r['name']:22s} x {r['x']} y {r['y']} top {r['z_top']:5.1f}  bore {r['port_bore']}  vol {r['volume_mm3']}")
    print("resin, mm3:", round(sum(r["volume_mm3"] for r in info)))
    return placed


if __name__ == "__main__":
    main()
