"""Servo lead-screw syringe driver for a 10 mL Luer-lock syringe. Parametric CAD (build123d).

    uv run python pump/syringe_driver.py                      # build, check, export to pump/out/
    uv run python pump/syringe_driver.py --set barrel_od=16.2 --set rod_clamp_d=12.7

Mechanism: an STS3215 bus servo (SO-101 kit) turns an M5 threaded rod. A nut trapped in a printed
pusher rides the rod; the pusher holds the syringe thumb pad so it can push and pull. Three printed
parts: frame, pusher, coupler. Nothing here has been printed or assembled.

Frame of reference (also the frame's print orientation): X along the syringe, +X toward the outlet,
flange rear face at X = 0. Y across. Z up, base top at Z = 0. The syringe axis is (Y=0, Z=h); the
screw axis is (Y=D, Z=h).

Servo geometry is read from STS3215_03a.step in github.com/TheRobotStudio/SO-ARM100 (STEP/SO100/),
measured by script on 2026-12-13: body 45.4 x 24.8 x 28.8 mm, output axis 10.2 mm from one end,
horn disc 20 mm dia x 2.5 mm with four 2.5 mm holes at (+-4.95, +-4.95) (14 mm bolt circle, M3),
body holes 1.5 mm dia (M2 self-tapping) on the horn face 8.3 and 29.0 mm from the axis, +-10.25 mm
across (the opposite face has them at 8.3 and 32.8, so the far pair here is a slot covering both).
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, fields
from pathlib import Path

from build123d import (Align, Axis, Box, Compound, Cylinder, Mesher, Pos, RegularPolygon, Rot,
                       export_step, extrude, import_step)

OUT = Path(__file__).parent / "out"


@dataclass
class P:
    # ---- syringe: MEASURE THESE (defaults are typical 10 mL values, not Cooper's syringe) ----
    barrel_od: float = 16.5        # barrel outside diameter
    barrel_len: float = 85.0       # flange to shoulder (envelope check only)
    flange_w: float = 31.0         # flange long width (wings)
    flange_minor: float = 21.0     # flange short width
    flange_t: float = 2.0          # flange thickness
    pad_d: float = 21.0            # thumb-pad diameter
    pad_t: float = 2.0             # thumb-pad thickness
    stem_w: float = 13.5           # plunger stem width across the ribs
    gap_empty: float = 12.0        # flange rear face to thumb-pad front face, plunger at 0 mL
    gap_full: float = 73.0         # same, plunger at 10 mL
    # ---- mounting ----
    rod_clamp_d: float = 12.0      # lab-stand rod diameter
    # ---- hardware ----
    screw_d: float = 5.0           # M5 threaded rod
    nut_af: float = 8.0            # M5 nut across flats
    nut_h: float = 4.0             # M5 nut height (DIN 934; measure if nyloc)
    washer_t: float = 1.0
    horn_screw_len: float = 12.0   # M3 screws coupler -> horn; coupler thickness = this - 2.5
    # ---- print fits ----
    fit: float = 0.25              # sliding clearance per side
    base_t: float = 4.0
    guide_w: float = 3.0
    guide_h: float = 12.0
    pusher_len: float = 36.0
    lip: float = 2.5               # pusher wall in front of the thumb pad

    # ---- servo constants (see module docstring for the source) ----
    SV_W = 24.8; SV_BELOW = 10.2; SV_ABOVE = 35.2; SV_DEPTH = 28.8
    HORN_R = 10.0; HORN_T = 2.5; HORN_GAP = 2.8      # horn face to mounting bosses
    HOLE_NEAR = 8.3; HOLE_FAR = (29.0, 32.8); HOLE_ACROSS = 10.25
    HORN_BC_XY = 4.95

    # ---- derived ----
    @property
    def h(self): return max(self.flange_w / 2 + 1.0, self.pad_d / 2 + 3.0, self.SV_BELOW + 2.0)
    @property
    def coupler_t(self): return self.horn_screw_len - 2.5
    @property
    def coupler_r(self): return 12.0
    @property
    def D(self): return max(self.flange_w / 2 + 11.0, self.barrel_od / 2 + 3.0 + self.coupler_r + 1.0)
    @property
    def stroke(self): return self.gap_full - self.gap_empty
    def xf(self, s):               # pusher front face when the pad has moved s mm back from empty
        return -(self.gap_empty + s) + 0.3 + self.lip
    @property
    def stack(self): return 5.0 + 0.3 + self.washer_t + self.nut_h + self.coupler_t   # pier..horn
    @property
    def xh(self):                  # horn outer face
        return max(self.flange_t + 0.5 + self.coupler_t, self.xf(0) + 0.5 + self.stack)
    @property
    def pier(self): return (self.xh - self.stack, self.xh - self.stack + 5.0)
    @property
    def yL(self): return -(self.pad_d / 2 + 0.3 + 3.0)
    @property
    def yR(self): return self.D + 9.0
    @property
    def x_end(self): return self.xf(self.stroke) - self.pusher_len - 3.0    # end wall inner face
    @property
    def top(self): return self.h + 6.0
    @property
    def rod_len_min(self): return math.ceil(self.xh - 2.5 - (self.xf(self.stroke) - 10 - self.nut_h))


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def xcyl(r, x0, x1, y, z):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, x1 - x0)


def ycyl(r, y0, y1, x, z):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, y1 - y0)


def zcyl(r, z0, z1, x, y):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, z1 - z0)


def hexprism(af, depth):
    """Hex pocket, axis Z, from z=0 up."""
    return extrude(RegularPolygon(af / 2, 6, major_radius=False), depth)


# =====================================================================================================
def frame(p: P):
    h, D, bt = p.h, p.D, p.base_t
    y_lo = p.yL - p.fit - p.guide_w                 # outer face of the syringe-side guide wall
    y_hi = D + 15.2                                 # outer face of the servo wall
    xe1 = p.x_end; xe0 = xe1 - 4.0
    x1 = max(p.xh + p.HORN_GAP + p.SV_DEPTH + 5.0, 61.0)
    lip_w = 12.0
    f = box(xe0, x1, y_lo - lip_w, y_hi + lip_w, -bt, 0)

    # guide walls and end wall
    f += box(xe0, -0.15, y_lo, y_lo + p.guide_w, 0, p.guide_h)
    f += box(xe0, p.pier[1], p.yR + p.fit, p.yR + p.fit + p.guide_w, 0, p.guide_h)
    f += box(xe0, xe1, y_lo, p.yR + p.fit + p.guide_w, 0, p.top)
    f -= box(xe0 - 1, xe1 + 1, D - p.screw_d / 2 - 1.5, D + p.screw_d / 2 + 1.5, h - p.screw_d / 2 - 1.5, p.top + 1)

    # flange slot: back wall (stem notch) and front wall (barrel notch)
    ys = p.flange_minor / 2 + 2.0
    f += box(-3.15, -0.15, y_lo, ys, 0, p.top)
    sw = p.stem_w / 2 + 0.75
    f -= box(-4, 0, -sw, sw, h - sw, p.top + 1)
    xw0 = p.flange_t + 0.15
    f += box(xw0, xw0 + 4, y_lo, ys, 0, p.top)
    br = p.barrel_od / 2 + 0.2
    f -= xcyl(br, xw0 - 1, xw0 + 5, 0, h) + box(xw0 - 1, xw0 + 5, -br, br, h, p.top + 1)

    # snap saddle near the far end of the barrel
    xs = 55.0
    zt = h + 0.35 * p.barrel_od / 2
    f += box(xs, xs + 6, -br - 1.8, br + 1.8, 0, zt)
    f -= xcyl(br, xs - 1, xs + 7, 0, h)

    # thrust pier: rod bushing just behind the coupler
    f += box(p.pier[0], p.pier[1], D - 7, p.yR + p.fit + p.guide_w, 0, h + 7)
    f -= xcyl(p.screw_d / 2 + 0.3, p.pier[0] - 1, p.pier[1] + 1, D, h)

    # servo wall (horn pokes through), cheeks, pedestal
    xa, xb = p.xh + 0.2, p.xh + p.HORN_GAP
    zw = h + p.SV_ABOVE + 2.0
    f += box(xa, xb, D - 15.2, D + 15.2, 0, zw)
    f -= xcyl(p.HORN_R + 1.2, xa - 1, xb + 1, D, h)
    for sy in (-1, 1):
        y = D + sy * p.HOLE_ACROSS
        f -= xcyl(1.15, xa - 1, xb + 1, y, h + p.HOLE_NEAR)
        f -= xcyl(1.15, xa - 1, xb + 1, y, h + p.HOLE_FAR[0]) + xcyl(1.15, xa - 1, xb + 1, y, h + p.HOLE_FAR[1])
        f -= box(xa - 1, xb + 1, y - 1.15, y + 1.15, h + p.HOLE_FAR[0], h + p.HOLE_FAR[1])
        yc0 = D + sy * (p.SV_W / 2 + 0.3)
        f += box(xb, xb + 20, min(yc0, yc0 + sy * 2.5), max(yc0, yc0 + sy * 2.5), 0, h + 20)
    f += box(xb, xb + p.SV_DEPTH + 2.0, D - p.SV_W / 2 - 0.3, D + p.SV_W / 2 + 0.3, 0, h - p.SV_BELOW - 0.2)

    # base slots for M3/M4 screws (4.5 x 10) in both lips
    for y in (y_lo - lip_w / 2, y_hi + lip_w / 2):
        for x in (xe0 + 14, x1 - 14):
            f -= box(x - 5, x + 5, y - 2.25, y + 2.25, -bt - 1, 1) + zcyl(2.25, -bt - 1, 1, x - 5, y) + zcyl(2.25, -bt - 1, 1, x + 5, y)

    # lab-stand rod clamp: bore along X, slit upward, two M4 pinch screws along Y with drop-in nuts
    r = p.rod_clamp_d / 2 + 0.15
    yc, zc = y_hi + 11.0, -bt + 4.0 + r
    zs = zc + r + 3.75
    xc0, xc1 = -45.0, -15.0
    f += box(xc0, xc1, y_hi, yc + 11, -bt, zs + 5.5)
    f -= xcyl(r, xc0 - 1, xc1 + 1, yc, zc)
    f -= box(xc0 - 1, xc1 + 1, yc - 0.75, yc + 0.75, zc, zs + 7)
    for x in (xc0 + 7.5, xc1 - 7.5):
        f -= ycyl(2.25, y_hi - 1, yc + 12, x, zs)
        f -= box(x - 3.65, x + 3.65, yc - 8.3, yc - 4.5, zs - 4.3, zs + 7)
    return f


def pusher(p: P, s=0.0):
    """Pusher at pad travel s (mm back from the empty position). Prints as modelled, flat face down."""
    h, D = p.h, p.D
    xf = p.xf(s); xr = xf - p.pusher_len
    z0, zt = 0.2, p.top
    b = box(xr, xf, p.yL, p.yR, z0, zt)
    pr = p.pad_d / 2 + 0.3
    b -= box(xf - p.lip - p.pad_t - 0.6, xf - p.lip, -pr, pr, h - pr, zt + 1)            # pad slot
    sw = p.stem_w / 2 + 0.5
    b -= box(xf - p.lip - 0.1, xf + 1, -sw, sw, h - sw, zt + 1)                           # stem slot
    b -= xcyl(p.screw_d / 2 + 0.5, xr - 1, xf + 1, D, h)                                  # rod clearance
    xn = xf - 10.0
    b -= box(xn - p.nut_h / 2 - 0.15, xn + p.nut_h / 2 + 0.15, D - p.nut_af / 2 - 0.15, D + p.nut_af / 2 + 0.15,
             h - p.nut_af / math.sqrt(3) - 0.2, zt + 1)                                   # drop-in nut
    return b


def coupler(p: P):
    """Print orientation: rod-side face on the bed (z=0), horn face up with the nut pocket open."""
    t = p.coupler_t
    c = Cylinder(p.coupler_r, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
    c -= Pos(0, 0, 3.0) * Rot(0, 0, 30) * hexprism(p.nut_af + 0.3, t)                     # nut + screw-head relief
    c -= zcyl(p.screw_d / 2 + 0.25, -1, t + 1, 0, 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c -= zcyl(1.7, -1, t + 1, sx * p.HORN_BC_XY, sy * p.HORN_BC_XY)
    return c


def place_coupler(p: P, c):
    return Pos(p.xh - p.coupler_t, p.D, p.h) * Rot(0, 90, 0) * c


# ---- envelopes of bought parts, for the collision checks and the assembly file ----
def syringe(p: P, s=0.0):
    h = p.h; g = p.gap_empty + s
    return (xcyl(p.barrel_od / 2, 0, p.barrel_len, 0, h) + box(0, p.flange_t, -p.flange_minor / 2, p.flange_minor / 2, h - p.flange_w / 2, h + p.flange_w / 2)
            + xcyl(4.0, p.barrel_len, p.barrel_len + 12, 0, h)
            + xcyl(p.stem_w / 2, -g, 0, 0, h) + xcyl(p.pad_d / 2, -g - p.pad_t, -g, 0, h))


def servo(p: P):
    h, D = p.h, p.D
    xb = p.xh + p.HORN_GAP
    return (box(xb + 0.05, xb + p.SV_DEPTH, D - p.SV_W / 2, D + p.SV_W / 2, h - p.SV_BELOW, h + p.SV_ABOVE)
            + xcyl(p.HORN_R, p.xh, p.xh + p.HORN_T, D, h) + xcyl(4.5, p.xh + p.HORN_T, xb + 0.1, D, h)
            + xcyl(p.HORN_R, xb + p.SV_DEPTH, xb + p.SV_DEPTH + 3.3, D, h))


def rod_and_nuts(p: P, length=None):
    L = length or (p.rod_len_min + 5)
    xj = p.xh - p.coupler_t
    return (xcyl(p.screw_d / 2, p.xh - 2.5 - L, p.xh - 2.5, p.D, p.h)
            + xcyl(p.nut_af / 2, xj - p.nut_h, xj, p.D, p.h) + xcyl(5.0, xj - p.nut_h - p.washer_t, xj - p.nut_h, p.D, p.h))


# =====================================================================================================
def vol(a, b):
    try:
        i = a & b
        return 0.0 if i is None else sum(s.volume for s in i.solids())
    except Exception as e:                                  # an empty intersection can raise
        return 0.0 if "empty" in str(e).lower() or "null" in str(e).lower() else float("nan")


def check(p: P, parts):
    """Returns a list of (name, ok, detail). Geometry checks only: no claim about the printed object."""
    fr, pu0, co = parts["frame"], parts["pusher"], parts["coupler"]
    out = []
    for n, s in parts.items():
        bb = s.bounding_box().size
        out.append((f"{n}: one valid solid", len(s.solids()) == 1 and s.is_valid, f"{len(s.solids())} solid(s), {s.volume / 1000:.1f} cm3"))
        dims = sorted((bb.X, bb.Y, bb.Z), reverse=True)
        out.append((f"{n}: fits 256 x 256 bed", dims[0] <= 250 and dims[1] <= 250, f"{bb.X:.0f} x {bb.Y:.0f} x {bb.Z:.0f} mm"))
    sv, cpl, rd = servo(p), place_coupler(p, co), rod_and_nuts(p)
    worst = {"frame x pusher": 0.0, "frame x syringe": 0.0, "pusher x syringe": 0.0, "pusher x rod": 0.0}
    n = 7
    for i in range(n):
        s = p.stroke * i / (n - 1)
        pu, sy = pusher(p, s), syringe(p, s)
        for k, (a, b) in {"frame x pusher": (fr, pu), "frame x syringe": (fr, sy), "pusher x syringe": (pu, sy),
                          "pusher x rod": (pu, rd)}.items():
            worst[k] = max(worst[k], vol(a, b))
    for k, v in worst.items():
        out.append((f"no overlap over full stroke ({n} positions): {k}", v < 1e-3, f"{v:.3f} mm3"))
    for k, (a, b) in {"frame x servo": (fr, sv), "frame x coupler": (fr, cpl), "frame x rod+nuts": (fr, rd),
                      "coupler x servo": (cpl, sv), "coupler x syringe": (cpl, syringe(p, 0)),
                      "servo x syringe": (sv, syringe(p, 0)), "pusher(empty) x coupler": (pu0, cpl)}.items():
        v = vol(a, b)
        out.append((f"no overlap: {k}", v < 1e-3, f"{v:.3f} mm3"))
    out.append(("pusher front clears pier at 0 mL", p.xf(0) < p.pier[0], f"gap {p.pier[0] - p.xf(0):.1f} mm"))
    out.append(("pusher front clears flange back wall at 0 mL", p.xf(0) < -3.15, f"gap {-3.15 - p.xf(0):.1f} mm"))
    return out


def main(argv):
    p = P()
    names = {f.name: f.type for f in fields(P)}
    for i, a in enumerate(argv):
        if a == "--set":
            k, v = argv[i + 1].split("=")
            if k not in names:
                sys.exit(f"unknown parameter {k}; known: {', '.join(names)}")
            setattr(p, k, float(v))
    OUT.mkdir(exist_ok=True)
    parts = {"frame": frame(p), "pusher": pusher(p, 0), "coupler": coupler(p)}
    results = check(p, parts)

    for n, s in parts.items():
        s.label = n
        export_step(s, str(OUT / f"{n}.step"))
        m = Mesher()
        m.add_shape(s, linear_deflection=0.02, angular_deflection=0.2)
        m.write(str(OUT / f"{n}.3mf"))
        back = import_step(str(OUT / f"{n}.step"))
        ok = len(back.solids()) == 1 and abs(back.volume - s.volume) < 1e-3 * s.volume
        results.append((f"{n}.step read back: one solid, same volume", ok, f"{back.volume / 1000:.2f} cm3"))
        m2 = Mesher()
        sh = m2.read(str(OUT / f"{n}.3mf"))
        v3 = sum(x.volume for x in sh)
        results.append((f"{n}.3mf read back: volume within 1%", abs(v3 - s.volume) < 0.01 * s.volume, f"{v3 / 1000:.2f} cm3, {m2.triangle_counts} triangles"))

    labelled = []
    for n, s in [("frame", parts["frame"]), ("pusher_at_0mL", parts["pusher"]), ("coupler", place_coupler(p, parts["coupler"])),
                 ("ENVELOPE_servo_STS3215", servo(p)), ("ENVELOPE_syringe_10mL_empty", syringe(p, 0)),
                 ("ENVELOPE_M5_rod_nut_washer", rod_and_nuts(p))]:
        s.label = n
        labelled.append(s)
    export_step(Compound(children=labelled, label="syringe_driver_assembly"), str(OUT / "assembly.step"))

    lines = ["Geometry checks (CAD only; nothing printed or assembled)", ""]
    lines += [f"[{'PASS' if ok else 'FAIL'}] {n}  ({d})" for n, ok, d in results]
    lines += ["", "Derived dimensions (mm):",
              f"axis height h = {p.h:.1f}, screw offset D = {p.D:.1f}, stroke = {p.stroke:.1f}, horn face x = {p.xh:.1f}",
              f"coupler thickness = {p.coupler_t:.1f} (for M3 x {p.horn_screw_len:.0f} horn screws)",
              f"minimum threaded-rod length = {p.rod_len_min} mm (longer is fine: it exits through the end-wall notch)",
              "", "Parameters:"] + [f"  {f.name} = {getattr(p, f.name)}" for f in fields(P)]
    (OUT / "checks.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
