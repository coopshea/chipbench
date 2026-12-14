"""Print-limit coupon, version 2 (2026-12-13): open channels sealed with film, ports pierced through the film.

Slide size, 75 x 25 x 4 mm. Print flat, this face up (away from the build platform).
  - Seven square channels, 0.2 to 0.8 mm, 15 mm long, each with a 1.3 mm through port at both ends
    (18G blunt needle, 1.27 mm outside). Narrowest channel is at the end with the cut-off corner.
  - A film window: 3 mm wide, 0.3 mm deep, 7 mm long, with its own two ports. It shows how the film looks and
    sags over a wide unsupported span, dry and filled.
  - Needle-fit holes with no channels: a row of six for the 18G needle (1.20 to 1.45 mm) on the long edge by
    the channel outlets, and six for the 21G needle (0.80 to 1.05 mm) on the other long edge. Sizes rise
    left to right, starting at the cut corner.
Ports and fit holes go right through (changed later on 2026-12-13): they wash out better, and a needle can enter
from below with the film left whole, or from above through the film with a strip of film closing the bottom.

    uv run designs/coupon_v2.py        checks, then writes out/coupon_v2/coupon_v2.stl and .step

Nothing here is measured yet; the limits it brackets are the assumed ones in process.yaml.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chipbench import Channel, Chip, Port, build_solid, check

SIZES = [0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8]
X0, PITCH, Y_IN, Y_OUT, PORT, T, FLOOR = 7.0, 9.0, 5.0, 20.0, 1.3, 4.0, 1.0
FIT_18G = [1.20, 1.25, 1.30, 1.35, 1.40, 1.45]
FIT_21G = [0.80, 0.85, 0.90, 0.95, 1.00, 1.05]
WIN_X = X0 + 7 * PITCH                      # 70.0


def chip():
    ch, ports = [], []
    for i, s in enumerate(SIZES):
        x = X0 + i * PITCH
        ch.append(Channel([(x, Y_IN), (x, Y_OUT)], width=s, depth=s, name=f"c{s}"))
        ports += [Port((x, Y_IN), "inlet", f"in{s}", dia=PORT), Port((x, Y_OUT), "outlet", f"out{s}", dia=PORT)]
    ch.append(Channel([(WIN_X, 9.0), (WIN_X, 16.0)], width=3.0, depth=0.3, name="window"))
    ports += [Port((WIN_X, 9.0), "inlet", "win_in", dia=PORT), Port((WIN_X, 16.0), "outlet", "win_out", dia=PORT)]
    return Chip(name="coupon_v2", process="form_open", size=(75.0, 25.0, T), channels=ch, ports=ports,
                notes="Coupon v2: channels 0.2 to 0.8 mm, a 3 mm film window, needle-fit holes. Not measured yet.")


def fit_holes():
    """(x, y, dia) of the needle-fit holes, between the channel columns."""
    xs = [X0 + (i + 0.5) * PITCH for i in range(6)]
    return [(x, 23.0, d) for x, d in zip(xs, FIT_18G)] + [(x, 2.0, d) for x, d in zip(xs, FIT_21G)]


def solid():
    from build123d import Align, Cylinder, Polygon, Pos, extrude
    c = chip()
    part = build_solid(c)                                   # ports are through-holes
    for x, y, d in fit_holes():
        part -= Pos(x, y, -0.01) * Cylinder(d / 2, T + 0.02, align=(Align.CENTER, Align.CENTER, Align.MIN))
    # cut the corner next to the 0.2 mm channel so the coupon cannot be read backwards
    part -= extrude(Polygon((0, 0), (2.5, 0), (0, 2.5), align=None), amount=T)
    return part


if __name__ == "__main__":
    from build123d import export_step, export_stl
    c = chip()
    res = check(c)
    bad = [r for r in res if not r["pass"]]
    print(f"checks: {len(res) - len(bad)}/{len(res)} pass")
    for r in bad:
        print("  FAIL", r["check"], r["detail"])
    out = Path(__file__).resolve().parents[1] / "out" / "coupon_v2"
    out.mkdir(parents=True, exist_ok=True)
    s = solid()
    export_stl(s, str(out / "coupon_v2.stl"), tolerance=0.005, angular_tolerance=0.05)
    export_step(s, str(out / "coupon_v2.step"))
    bb = s.bounding_box()
    print("solids:", len(s.solids()), " volume mm3:", round(s.volume, 1), " size:", [round(v, 2) for v in (bb.size.X, bb.size.Y, bb.size.Z)])
    print("wrote", out / "coupon_v2.stl")
