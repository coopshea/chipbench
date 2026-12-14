"""Build pump/assembly_guide.html: a picture-first assembly guide for the compact syringe driver.
Every drawing is a hidden-line projection of the real CAD (STEP parts exported from Fusion).

    uv run python pump/assembly_guide.py [path/to/STS3215_03a.step]

The optional argument is the servo model from github.com/TheRobotStudio/SO-ARM100 (STEP/SO100);
without it the servo is drawn as a plain block with a horn.
"""
import math
import re
import sys
import tempfile
from pathlib import Path

from build123d import (Align, Box, Compound, Cone, Cylinder, ExportSVG, Matrix, Pos, RegularPolygon, Rot,
                       extrude, import_step)

HERE = Path(__file__).parent
OUT = HERE / "out" / "compact"
D = 24.5                                   # screw axis offset (fusion_compact.py)
FT, G0, STROKE = 2.0, 15.5, 58.9
XP = -FT - G0                              # thumb-pad front face with the plunger at 0 mL
XF = XP - 0.5                              # pusher boss front
BORE_R = 16.5 / 2 + 0.2
ZB_BOLT = BORE_R + 0.8 + 1.7


def xcyl(r, x0, x1, y=0.0, z=0.0):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, abs(x1 - x0))


def ycyl(r, y0, y1, x=0.0, z=0.0):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, abs(y1 - y0))


def nut(af, h, bore, axis="x"):
    n = extrude(RegularPolygon(af / 2, 6, major_radius=False), h) - Cylinder(bore / 2, 3 * h)
    n = Pos(0, 0, -h / 2) * n
    return Rot(0, 90, 0) * n if axis == "x" else (Rot(90, 0, 0) * n if axis == "y" else n)


def screw_x(d, length, head_r, head_h, direction=1):
    """Screw along X, head at the origin side, shank pointing in +X (direction=1) or -X."""
    s = xcyl(head_r, -head_h, 0) + xcyl(d / 2, 0, length)
    return s if direction == 1 else Rot(0, 0, 180) * s


def screw_y(d, length, head_r, head_h):
    return ycyl(head_r, -head_h, 0) + ycyl(d / 2, 0, length)


def arrow(p0, p1, r=0.9):
    """3D arrow from p0 to p1."""
    import numpy as np
    a, b = np.array(p0, float), np.array(p1, float)
    L = float(np.linalg.norm(b - a))
    head = min(6.0, L * 0.45)
    shaft = Cylinder(r, L - head, align=(Align.CENTER, Align.CENTER, Align.MIN)) + Pos(0, 0, L - head) * Cone(2.4, 0.01, head, align=(Align.CENTER, Align.CENTER, Align.MIN))
    d = (b - a) / L
    rot_y = math.degrees(math.acos(max(-1, min(1, d[2]))))
    rot_z = math.degrees(math.atan2(d[1], d[0]))
    return Pos(*a) * Rot(0, 0, rot_z) * Rot(0, rot_y, 0) * shaft


# ---------------------------------------------------------------- parts in assembly coordinates
body = import_step(str(OUT / "body.step"))
pusher0 = import_step(str(OUT / "pusher.step"))           # plunger at 0 mL
coupler = import_step(str(OUT / "coupler.step"))
S_VIEW = 30.0                                             # pusher travel used in the drawings
ROD_DRAWN = 175.0                                         # the real rod is 250 mm; drawn shortened


def pusher(s=S_VIEW):
    return Pos(-s, 0, 0) * pusher0


def rod():
    return xcyl(2.5, -2.7 - ROD_DRAWN, -2.7, D, 0)


def servo():
    if len(sys.argv) > 1:
        s = import_step(sys.argv[1])
        # CAD frame (output axis along Z at x=12.5, horn face z=18.7) -> assembly frame (axis along X at Y=D, horn face x=-0.2)
        return s.transform_geometry(Matrix([[0, 0, -1, 18.5], [-1, 0, 0, D + 12.5], [0, 1, 0, 0], [0, 0, 0, 1]]))
    b = Pos(4.1 + 14.4, D + 12.5, 0) * Box(28.8, 45.4, 24.8)
    return b + xcyl(10, -0.2, 2.3, D, 0) + xcyl(4.5, 2.3, 4.1, D, 0)


def syringe(s=S_VIEW):
    xp = XP - s
    barrel = xcyl(8.25, 0, 85) - xcyl(7.3, 2, 86)
    flange = Pos(-FT / 2, 0, 0) * Box(FT, 18.6, 30)
    tip = xcyl(4.0, 85, 92) + xcyl(2.2, 92, 99)
    plunger = xcyl(6.9, xp, 60) + xcyl(17.3 / 2, xp - 1.7, xp)
    return barrel + flange + tip + plunger


M5 = lambda: nut(7.6, 3.5, 5.0, "x")
M3N_Y = lambda: nut(5.5, 2.4, 3.0, "y")
M3N_X = lambda: nut(5.5, 2.4, 3.0, "x")
X_NUT_FRONT, X_NUT_REAR = XF - 4, XF - 36                 # pusher nut pockets at 0 mL
X_JAM, X_CNUT = -9.7 - 1.75, -0.2 - 9.5 + 3 + 1.75        # jam nut centre, coupler pocket nut centre
HORN_XY = [(sy, sz) for sy in (-4.95, 4.95) for sz in (-4.95, 4.95)]
M2_YZ = [(D + 8.3, 10.25), (D + 8.3, -10.25), (D + 30.9, 10.25), (D + 30.9, -10.25)]


def rod_assembly(dx=0.0, s=S_VIEW):
    """Rod with pusher (two nuts inside), jam nut, coupler and its nut, shifted by dx."""
    parts = [rod(), pusher(s), Pos(X_NUT_FRONT - s, D, 0) * M5(), Pos(X_NUT_REAR - s, D, 0) * M5(),
             Pos(X_JAM, D, 0) * M5(), coupler, Pos(X_CNUT, D, 0) * M5()]
    return [Pos(dx, 0, 0) * p for p in parts]


VIEW = (-1.0, -1.25, 0.95)                                # camera direction from the look-at point


def draw(shapes, arrows=(), ghosts=(), view=VIEW):
    """Hidden-line SVG. Returns the inner SVG markup with strokes set by CSS classes."""
    everything = Compound(children=list(shapes) + list(ghosts))
    bb = everything.bounding_box()
    c = bb.center()
    origin = (c.X + view[0] * 600, c.Y + view[1] * 600, c.Z + view[2] * 600)
    ex = ExportSVG(scale=1.0, margin=6)
    ex.add_layer("solid", line_weight=0.55)
    ex.add_layer("ghost", line_weight=0.3)
    ex.add_layer("arrow", line_weight=0.9)
    vis, _ = Compound(children=list(shapes)).project_to_viewport(origin, (0, 0, 1), (c.X, c.Y, c.Z))
    ex.add_shape(vis, layer="solid")
    if ghosts:
        g, _ = Compound(children=list(ghosts)).project_to_viewport(origin, (0, 0, 1), (c.X, c.Y, c.Z))
        ex.add_shape(g, layer="ghost")
    if arrows:
        a, _ = Compound(children=list(arrows)).project_to_viewport(origin, (0, 0, 1), (c.X, c.Y, c.Z))
        ex.add_shape(a, layer="arrow")
    with tempfile.NamedTemporaryFile(suffix=".svg") as t:
        ex.write(t.name)
        svg = Path(t.name).read_text()
    svg = svg[svg.index("<svg"):]
    svg = re.sub(r'\s(width|height)="[^"]*"', "", svg, count=2)
    svg = re.sub(r'stroke="[^"]*"', "", svg)
    for layer in ("solid", "ghost", "arrow"):
        svg = svg.replace(f'id="{layer}"', f'class="{layer}"')
    return svg.replace("<svg", '<svg role="img"', 1)


# ---------------------------------------------------------------- the steps
def steps():
    s = S_VIEW
    out = []
    # 1 nuts into the pusher, rod in from the front
    p = Pos(0, 0, 0) * pusher0
    out.append(dict(
        title="Nuts into the pusher, then the rod",
        parts=["2 × M5 nut", "M5 rod"],
        note="Thread the rod in from the cradle end, through both nuts. Wind the pusher about 50 mm along.",
        svg=draw([p, Pos(X_NUT_FRONT, D, 24) * M5(), Pos(X_NUT_REAR, D, 24) * M5(), xcyl(2.5, XF + 28, XF + 28 + 110, D, 0)],
                 [arrow((X_NUT_FRONT, D, 19), (X_NUT_FRONT, D, 9)), arrow((X_NUT_REAR, D, 19), (X_NUT_REAR, D, 9)),
                  arrow((XF + 24, D, 0), (XF + 6, D, 0))])))
    # 2 jam nut, coupler, pocket nut
    base = [Pos(0, 0, 0) * q for q in (rod(), pusher(s), Pos(X_NUT_FRONT - s, D, 0) * M5(), Pos(X_NUT_REAR - s, D, 0) * M5())]
    out.append(dict(
        title="Lock the coupler to the rod end",
        parts=["2 × M5 nut", "coupler"],
        note="Jam nut on first. Rod through the flat face of the coupler. Second nut sits in the hex pocket, rod end flush with it. Tighten the jam nut against the coupler.",
        svg=draw(base + [Pos(X_JAM - 4, D, 0) * M5(), Pos(22, 0, 0) * coupler, Pos(X_CNUT + 44, D, 0) * M5()],
                 [arrow((16, D, 16), (2, D, 16)), arrow((X_CNUT + 40, D + 0, 16), (X_CNUT + 28, D, 16))])))
    # 3 servo into body
    sv = servo()
    m2 = [Pos(-16, y, z) * screw_x(2.0, 6, 1.9, 1.6) for y, z in M2_YZ]
    out.append(dict(
        title="Servo into the body",
        parts=["servo with horn", "4 × M2×6 (kit)"],
        note="Horn goes through the round hole. Screws go in from the plate side; the far pair sit in slots.",
        svg=draw([body, Pos(48, 0, 0) * sv] + m2,
                 [arrow((44, D + 12, 22), (28, D + 12, 22)), arrow((-22, D + 20, 18), (-8, D + 20, 18))])))
    # 4 coupler onto horn
    m3 = [Pos(-9.7 - 34 - 3, D + y, z) * screw_x(3.0, 12, 2.75, 3.0) for y, z in HORN_XY]
    out.append(dict(
        title="Coupler onto the horn",
        parts=["4 × M3×12"],
        note="Screws go in from the rod side. If a head catches the jam nut, turn the jam nut a few degrees. Stop if a screw bottoms out before it clamps.",
        svg=draw([body, sv] + rod_assembly(-24) + [Pos(0, 0, 0) * m for m in m3],
                 [arrow((-20, D, 20), (-6, D, 20))])))
    # 5 test
    out.append(dict(
        title="Plug in and test with no syringe",
        parts=["servo cable", "driver board", "power", "USB"],
        note="Hold the pusher so it cannot spin. A positive prime should move it toward the servo.",
        code=["uv run --with pyserial python pump/pump.py scan", "uv run --with pyserial python pump/pump.py home 0 --ml 5",
              "uv run --with pyserial python pump/pump.py prime 0 200"],
        svg=draw([body, sv] + rod_assembly(0), [arrow((XF - s - 44, D, 18), (XF - s - 26, D, 18))])))
    # 6 syringe in, pinch bolt
    bolt = Pos(6, -12 - 22, ZB_BOLT) * screw_y(3.0, 25, 2.75, 3.0)
    n6 = Pos(6, BORE_R + 3.1, ZB_BOLT + 22) * M3N_Y()
    out.append(dict(
        title="Syringe in, pinch bolt across",
        parts=["10 mL syringe", "M3×25", "M3 nut"],
        note="Set the plunger to where the pusher is. Flange behind the body, wings up and down. Swing the pusher up under the thumb pad and press the pad into the cradle.",
        svg=draw([body, sv] + rod_assembly(0) + [Pos(0, 0, 42) * syringe(s), bolt, n6],
                 [arrow((40, 0, 34), (40, 0, 18)), arrow((6, -30, ZB_BOLT + 8), (6, -18, ZB_BOLT + 8)),
                  arrow((6, BORE_R + 3.1, ZB_BOLT + 17), (6, BORE_R + 3.1, ZB_BOLT + 7))])))
    # 7 pad clamp
    xb = XP - s - 9.5
    out.append(dict(
        title="Clamp the thumb pad",
        parts=["M3×8 to M3×12", "M3 nut"],
        note="Nut into the small pocket behind the pad. Screw in from the back until it just presses the pad against the lip. Then tell the driver the volume on the barrel.",
        code=["uv run --with pyserial python pump/pump.py home 0 --ml 5"],
        svg=draw([body, sv] + rod_assembly(0) + [syringe(s), Pos(xb - 20, 0, 0) * screw_x(3.0, 10, 2.75, 3.0),
                                                 Pos(XP - s - 5.25, 0, 20) * M3N_X(), Pos(6, -12, ZB_BOLT) * screw_y(3.0, 25, 2.75, 3.0)],
                 [arrow((xb - 16, -9, 0), (xb - 4, -9, 0)), arrow((XP - s - 5.25, 0, 15), (XP - s - 5.25, 0, 6))])))
    return out


def inventory():
    row = [("body", body), ("pusher", Pos(0, 0, 0) * pusher0), ("coupler", coupler)]
    return [(n, draw([sh])) for n, sh in row]


CSS = """
/* layout: one column of large numbered panels, picture first, like a flat-pack instruction sheet */
:root{--paper:#fbfbf8;--ink:#15171a;--mute:#5d6470;--rule:#d9dbd6;--panel:#ffffff;--accent:#0b57c2;
 --display:"Archivo","Helvetica Neue",Arial,sans-serif;--body:"Archivo","Helvetica Neue",Arial,sans-serif;--mono:"JetBrains Mono",ui-monospace,Menlo,monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--paper:#121416;--ink:#eceef0;--mute:#9aa3ad;--rule:#2c3136;--panel:#191c1f;--accent:#7fb0ff;color-scheme:dark}}
:root[data-theme="dark"]{--paper:#121416;--ink:#eceef0;--mute:#9aa3ad;--rule:#2c3136;--panel:#191c1f;--accent:#7fb0ff;color-scheme:dark}
body{background:var(--paper);color:var(--ink);font-family:var(--body);font-size:16px;line-height:1.45;
 padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:28px 56px}
.sheet{max-width:980px;margin:0 auto;display:flex;flex-direction:column;gap:28px}
header h1{font-family:var(--display);font-weight:800;font-size:clamp(1.9rem,5vw,3rem);letter-spacing:-0.02em;margin:0;text-wrap:balance;text-transform:uppercase}
header p{color:var(--mute);margin:6px 0 0;max-width:62ch}
.status{border:2px solid var(--ink);padding:10px 14px;font-size:0.92rem;max-width:70ch}
.inv{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0;border:2px solid var(--ink);background:var(--panel)}
.inv figure{margin:0;padding:14px;border-right:1px solid var(--rule);display:flex;flex-direction:column;gap:6px;min-width:0}
.inv figure:last-child{border-right:0}
.inv svg{width:100%;height:150px}
.inv figcaption{font-weight:700;text-transform:uppercase;letter-spacing:0.04em;font-size:0.82rem}
.hw{display:flex;flex-wrap:wrap;gap:8px 10px;padding:0;margin:0;list-style:none}
.hw li{border:1.5px solid var(--ink);padding:4px 10px;font-size:0.9rem;font-variant-numeric:tabular-nums;background:var(--panel)}
.hw b{font-weight:800}
.step{border:2px solid var(--ink);background:var(--panel);display:grid;grid-template-columns:minmax(0,1fr);position:relative}
.step .num{font-family:var(--display);font-weight:800;font-size:clamp(2.6rem,7vw,4.2rem);line-height:1;position:absolute;top:10px;left:16px}
.step .pic{padding:16px 16px 4px;overflow-x:auto}
.step .pic svg{display:block;width:100%;height:auto;max-height:520px;min-width:300px}
.step .txt{border-top:1px solid var(--rule);padding:12px 16px 16px;display:flex;flex-direction:column;gap:10px}
.step h2{font-family:var(--display);font-size:1.15rem;margin:0;font-weight:700;text-wrap:balance}
.step p{margin:0;color:var(--mute);max-width:68ch}
pre{font-family:var(--mono);font-size:0.8rem;background:var(--paper);border:1px solid var(--rule);padding:8px 10px;margin:0;overflow-x:auto;white-space:pre}
svg .solid{stroke:var(--ink);fill:none;stroke-linecap:round;stroke-linejoin:round}
svg .ghost{stroke:var(--mute);fill:none}
svg .arrow{stroke:var(--accent);fill:none;stroke-linecap:round;stroke-linejoin:round}
footer{color:var(--mute);font-size:0.85rem;max-width:70ch}
"""


def html():
    inv = "".join(f"<figure>{svg}<figcaption>1 × {n}</figcaption></figure>" for n, svg in inventory())
    hw = [("1", "servo + horn (kit)"), ("4", "M2×6 (kit)"), ("1", "M5 rod, 250 mm"), ("4", "M5 nut"), ("4", "M3×12"),
          ("1", "M3×25"), ("1", "M3×8–12"), ("2", "M3 nut"), ("1", "10 mL syringe")]
    hw_html = "".join(f"<li><b>{q} ×</b> {n}</li>" for q, n in hw)
    panels = []
    for i, st in enumerate(steps(), 1):
        code = f"<pre>{chr(10).join(st['code'])}</pre>" if st.get("code") else ""
        chips = "".join(f"<li>{p}</li>" for p in st["parts"])
        panels.append(f'<section class="step"><div class="num">{i}</div><div class="pic">{st["svg"]}</div>'
                      f'<div class="txt"><h2>{st["title"]}</h2><ul class="hw">{chips}</ul><p>{st["note"]}</p>{code}</div></section>')
    return f"""<title>Syringe Driver Assembly</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;700;800&family=JetBrains+Mono:wght@400&display=swap">
<style>{CSS}</style>
<div class="sheet">
<header><h1>Syringe driver</h1><p>Servo and M5 rod pushing a 10 mL syringe. Three printed parts, one channel. Drawings are projected from the CAD; the rod is drawn shorter than its 250 mm.</p></header>
<div class="status">Not yet test-assembled. If a part does not go together as drawn, stop and note which step.</div>
<div class="inv">{inv}</div>
<ul class="hw">{hw_html}</ul>
{''.join(panels)}
<footer>Blue arrows show the direction a part moves. Grease the rod where the pusher travels. To change the syringe: remove the pad clamp screw and the pinch bolt, lift the syringe out.</footer>
</div>
"""


if __name__ == "__main__":
    (HERE / "assembly_guide.html").write_text(html())
    print("wrote", HERE / "assembly_guide.html", round((HERE / "assembly_guide.html").stat().st_size / 1024), "KB")
