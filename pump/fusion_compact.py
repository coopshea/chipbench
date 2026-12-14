"""Compact servo syringe driver, built inside Autodesk Fusion (run as a Fusion script, or through
Fusion's MCP server). Three printed parts and nothing else:

  body     C-clamp for the syringe barrel (one M3 pinch bolt) + servo plate, one piece
  pusher   snap cradle for the thumb pad + two trapped M5 nuts riding the threaded rod
  coupler  bolts to the servo horn, locks the M5 rod

Frame: X along the syringe (+X = outlet), body rear face at X = 0 (the flange sits against it),
syringe axis at Y = 0, Z = 0; screw axis at Y = D, Z = 0. Dimensions in mm (Fusion works in cm; the
helpers convert). Syringe numbers are Cooper's caliper measurements of 2026-12-13 (flange thickness
was not measured and is still a typical value). Nothing printed or run.

Servo geometry: STS3215_03a.step from github.com/TheRobotStudio/SO-ARM100 (see syringe_driver.py).
"""
import math

import adsk.core
import adsk.fusion

# ---- syringe (measure and edit) ----
OD, FT, FL_W, FL_MINOR = 16.5, 2.0, 30.0, 18.6        # barrel OD; flange thickness, long, short
PAD_D, PAD_T, STEM_W = 17.3, 1.7, 13.9                # thumb pad; plunger stem width
G0, G1 = 15.5, 74.4                                   # flange rear face to pad front face at 0 and 10 mL
BARREL_LEN = 85.0
# ---- hardware ----
ROD, NUT_AF, NUT_H = 5.0, 7.6, 3.5                    # M5 rod and nut
NUT_FIT = 0.3                                         # per side on nut flats: takes a 7.6 or a standard 8.0 mm M5 nut
COUPLER_R, COUPLER_T = 10.5, 9.5                      # coupler thickness = M3 horn screw length (12) - 2.5
# ---- servo STS3215 (from CAD, see docstring) ----
SV_NEAR, SV_FAR, SV_HALF, SV_DEPTH = 10.2, 35.2, 12.4, 28.8
HORN_R, HORN_T, HORN_GAP = 10.0, 2.5, 2.8
# ---- derived ----
BORE_R = OD / 2 + 0.2
D = BORE_R + 5.55 + 0.3 + SV_NEAR                     # 24.5: leaves a 5.5 mm wall for the pinch-bolt nut
PLATE_T = HORN_GAP - 0.2                              # 2.6: the plate sits between horn and servo bosses
ZT, ZB = 15.2, -16.5                                  # body top and (flat) bottom
STROKE = G1 - G0
BOSS_LEN, NUT_SPAN, GUSSET = 40.0, 32.0, 14.0           # pusher boss on the rod; distance between its two nuts; corner gusset
ROD_LEN = 250.0                                       # uncut rod; only the first ~115 mm is used
NEW_DOC = True                                        # build in a new Fusion document, leave the open one alone
BUILD = True                                          # False: only compute and print the checks
OUT_DIR = "pump/out/compact"


def run(_context: str):
    app = adsk.core.Application.get()
    if NEW_DOC and BUILD:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    des = adsk.fusion.Design.cast(app.activeProduct)
    des.designType = adsk.fusion.DesignTypes.ParametricDesignType
    des.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType   # several components in one document
    root = des.rootComponent
    tm = adsk.fusion.TemporaryBRepManager.get()
    Pt, V = adsk.core.Point3D.create, adsk.core.Vector3D.create
    BT = adsk.fusion.BooleanTypes

    def box(x0, x1, y0, y1, z0, z1):
        c = Pt((x0 + x1) / 20, (y0 + y1) / 20, (z0 + z1) / 20)
        return tm.createBox(adsk.core.OrientedBoundingBox3D.create(c, V(1, 0, 0), V(0, 1, 0), (x1 - x0) / 10, (y1 - y0) / 10, (z1 - z0) / 10))

    def xcyl(r, x0, x1, y, z):
        return tm.createCylinderOrCone(Pt(x0 / 10, y / 10, z / 10), r / 10, Pt(x1 / 10, y / 10, z / 10), r / 10)

    def ycyl(r, y0, y1, x, z):
        return tm.createCylinderOrCone(Pt(x / 10, y0 / 10, z / 10), r / 10, Pt(x / 10, y1 / 10, z / 10), r / 10)

    def xhex(af, x0, x1, y, z, rot=0.0):
        h = None
        for a in (0, 60, 120):
            t = math.radians(a + rot)
            c = Pt((x0 + x1) / 20, y / 10, z / 10)
            s = tm.createBox(adsk.core.OrientedBoundingBox3D.create(c, V(1, 0, 0), V(0, math.cos(t), math.sin(t)), (x1 - x0) / 10, af / 10, 4.0))
            if h is None:
                h = s
            else:
                tm.booleanOperation(h, s, BT.IntersectionBooleanType)
        return h

    def plus(a, *bs):
        for b in bs:
            tm.booleanOperation(a, b, BT.UnionBooleanType)
        return a

    def minus(a, *bs):
        for b in bs:
            tm.booleanOperation(a, b, BT.DifferenceBooleanType)
        return a

    # ------------------------------------------------------------------ body
    y_end = D + SV_FAR + 0.3 + 2.5
    y_blk = D - SV_NEAR - 0.3                                  # clamp block face next to the servo
    b = box(0, PLATE_T, -12, y_end, ZB, ZT)                    # servo plate
    plus(b, box(0, 12, -12, y_blk, ZB, ZT))                    # clamp block
    plus(b, box(0, 22, y_blk, y_end, SV_HALF + 0.3, ZT), box(0, 22, y_blk, y_end, ZB, -SV_HALF - 0.3),
         box(0, 22, y_end - 2.5, y_end, ZB, ZT))               # cheeks above, below and at the end of the servo
    minus(b, xcyl(BORE_R, -1, 13, 0, 0), box(-1, 13, -BORE_R, BORE_R, 0, ZT + 1))   # barrel seat, open on top
    zb = BORE_R + 0.8 + 1.7                                    # M3 pinch bolt across the opening
    minus(b, ycyl(1.7, -13, y_blk - 1.0, 6, zb))
    minus(b, box(6 - 2.9, 6 + 2.9, BORE_R + 1.75, BORE_R + 1.75 + 2.7, zb - 3.4, ZT + 1))   # drop-in M3 nut
    minus(b, xcyl(HORN_R + 1.2, -1, PLATE_T, D, 0))            # horn passes through the plate
    for sz in (-10.25, 10.25):                                 # servo body screws, M2 self-tapping
        minus(b, xcyl(1.15, -1, PLATE_T + 1, D + 8.3, sz), xcyl(1.15, -1, PLATE_T + 1, D + 29.0, sz),
              xcyl(1.15, -1, PLATE_T + 1, D + 32.8, sz), box(-1, PLATE_T + 1, D + 29.0, D + 32.8, sz - 1.15, sz + 1.15))
    body = b

    # ------------------------------------------------------------------ pusher at pad travel s
    def pusher(s):
        xp = -FT - G0 - s                                      # thumb-pad front face
        pr = PAD_D / 2 + 0.3
        ztop = math.sqrt(pr ** 2 - (PAD_D / 2 - 0.25) ** 2)    # cradle wraps past centre: 0.25 mm snap per side
        zlo = -(pr + 3.0)
        xf = xp - 0.5                                          # boss front, clear of the coupler's jam nut
        p = box(xp - 8.3, xp + 2.8, -(pr + 3.0), 13.5, zlo, ztop)
        plus(p, box(xp - 8.3, xf, 13.5, D - 7, zlo, ztop), box(xf - BOSS_LEN, xf, D - 7, D + 7, zlo, 7.5))
        # corner gusset between the pad block and the boss (Cooper's chamfer, 2026-12-13)
        g = box(xp - 8.3 - GUSSET, xp - 8.3, D - 7 - GUSSET, D - 7, zlo, ztop)
        cc = Pt((xp - 8.3 - GUSSET / 2) / 10 - 2 / math.sqrt(2), (D - 7 - GUSSET / 2) / 10 - 2 / math.sqrt(2), 0)
        minus(g, tm.createBox(adsk.core.OrientedBoundingBox3D.create(cc, V(1, -1, 0), V(1, 1, 0), 8.0, 4.0, 8.0)))
        plus(p, g)
        minus(p, xcyl(pr, xp - PAD_T - 0.3, xp + 0.3, 0, 0))                                   # pad cradle
        sw = STEM_W / 2 + 0.3
        minus(p, xcyl(sw, xp + 0.2, xp + 3.8, 0, 0), box(xp + 0.2, xp + 3.8, -sw, sw, 0, ztop + 1))   # stem slot
        minus(p, xcyl(ROD / 2 + 0.5, xf - BOSS_LEN - 1, xf + 1, D, 0))                                   # rod clearance
        zn = -(NUT_AF / math.sqrt(3) + 0.2)
        minus(p, box(xf - 4 - NUT_H / 2 - 0.15, xf - 4 + NUT_H / 2 + 0.15, D - NUT_AF / 2 - NUT_FIT, D + NUT_AF / 2 + NUT_FIT, zn, 9),
              box(xf - 4 - NUT_SPAN - NUT_H / 2 - 0.6, xf - 4 - NUT_SPAN + NUT_H / 2 + 0.6, D - NUT_AF / 2 - NUT_FIT, D + NUT_AF / 2 + NUT_FIT, zn, 9))
        # M3 clamp screw on the syringe axis: presses the thumb pad forward onto the lip; nut drops in from the top
        minus(p, xcyl(1.7, xp - 9.5, xp - 2.0, 0, 0), box(xp - 6.6, xp - 3.9, -2.9, 2.9, -3.3, ztop + 1.5))
        return p

    # ------------------------------------------------------------------ coupler (in place on the horn)
    xh = -0.2                                                  # horn outer face
    c = xcyl(COUPLER_R, xh - COUPLER_T, xh, D, 0)
    minus(c, xhex(NUT_AF + 2 * NUT_FIT, xh - COUPLER_T + 3.0, xh + 1, D, 0, rot=30), xcyl(ROD / 2 + 0.25, xh - COUPLER_T - 1, xh + 1, D, 0))
    for sy in (-4.95, 4.95):
        for sz in (-4.95, 4.95):
            minus(c, xcyl(1.7, xh - COUPLER_T - 1, xh + 1, D + sy, sz))
    coupler = c

    # ------------------------------------------------------------------ bought parts (envelopes)
    servo = plus(box(HORN_GAP + 1.3, HORN_GAP + 1.3 + SV_DEPTH, D - SV_NEAR, D + SV_FAR, -SV_HALF, SV_HALF),
                 xcyl(HORN_R, xh, xh + HORN_T, D, 0), xcyl(4.5, xh + HORN_T, HORN_GAP + 1.3, D, 0),
                 xcyl(HORN_R, HORN_GAP + 1.3 + SV_DEPTH, HORN_GAP + 1.3 + SV_DEPTH + 3.3, D, 0))
    rod_len = ROD_LEN
    rod = plus(xcyl(ROD / 2, xh - 2.5 - rod_len, xh - 2.5, D, 0), xcyl(NUT_AF / 2 + 0.6, xh - COUPLER_T - NUT_H, xh - COUPLER_T, D, 0))

    def syringe(s):
        xp = -FT - G0 - s
        return plus(xcyl(OD / 2, 0, BARREL_LEN, 0, 0), box(-FT, 0, -FL_MINOR / 2, FL_MINOR / 2, -FL_W / 2, FL_W / 2),
                    xcyl(4.0, BARREL_LEN, BARREL_LEN + 12, 0, 0), xcyl(STEM_W / 2, xp, -FT, 0, 0), xcyl(PAD_D / 2, xp - PAD_T, xp, 0, 0))

    # ------------------------------------------------------------------ checks (boolean intersections)
    def overlap(a, b2):
        t = tm.copy(a)
        try:
            tm.booleanOperation(t, b2, BT.IntersectionBooleanType)
        except RuntimeError:
            return 0.0                                          # Fusion raises when the bodies are disjoint
        return t.volume * 1000.0

    print("parts: one lump each, volume cm3:")
    for n, s in (("body", body), ("pusher", pusher(0)), ("coupler", coupler)):
        bb = s.boundingBox
        print(f"  {n}: lumps={s.lumps.count} volume={s.volume:.1f} size={(bb.maxPoint.x - bb.minPoint.x) * 10:.0f} x {(bb.maxPoint.y - bb.minPoint.y) * 10:.0f} x {(bb.maxPoint.z - bb.minPoint.z) * 10:.0f} mm")
    print("self-test of the overlap check (expect > 0):", round(overlap(body, xcyl(5, -5, 5, 0, -12)), 1))
    worst = {}
    for i in range(7):
        s = STROKE * i / 6
        pu, sy = pusher(s), syringe(s)
        for k, (a, b2) in {"pusher x body": (pu, body), "pusher x syringe": (pu, sy), "pusher x coupler": (pu, coupler),
                           "pusher x rod+jam nut": (pu, rod), "pusher x servo": (pu, servo), "syringe x body": (sy, body),
                           "syringe x coupler": (sy, coupler), "syringe x servo": (sy, servo), "syringe x rod": (sy, rod)}.items():
            worst[k] = max(worst.get(k, 0.0), overlap(a, b2))
    for k, (a, b2) in {"body x servo": (body, servo), "body x coupler": (body, coupler), "body x rod": (body, rod),
                       "coupler x servo": (coupler, servo)}.items():
        worst[k] = overlap(a, b2)
    print("largest overlap over 7 pusher positions, mm3:")
    for k, v in worst.items():
        print(f"  {'PASS' if v < 1e-3 else 'FAIL'}  {k}: {v:.3f}")
    xp_full = -FT - G1
    print(f"rod must reach x = {xp_full - 0.5 - BOSS_LEN:.1f}; modelled rod ends at {xh - 2.5 - rod_len:.1f}")
    print(f"D = {D:.1f}, stroke = {STROKE:.1f}")

    if not BUILD:
        return
    # ------------------------------------------------------------------ put it in the design
    def make(name, brep, opacity=None):
        occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        comp = occ.component
        comp.name = name
        bf = comp.features.baseFeatures.add()
        bf.startEdit()
        comp.bRepBodies.add(brep, bf)
        bf.finishEdit()
        body_ = comp.bRepBodies.item(0)
        body_.name = name
        if opacity:
            body_.opacity = opacity
        return occ

    occs = {"body": make("body", body), "pusher": make("pusher", pusher(0)), "coupler": make("coupler", coupler),
            "servo": make("ENVELOPE servo STS3215", servo, 0.6), "syringe": make("ENVELOPE syringe barrel", plus(
                xcyl(OD / 2, 0, BARREL_LEN, 0, 0), box(-FT, 0, -FL_MINOR / 2, FL_MINOR / 2, -FL_W / 2, FL_W / 2), xcyl(4.0, BARREL_LEN, BARREL_LEN + 12, 0, 0)), 0.4),
            "plunger": make("ENVELOPE plunger", plus(xcyl(STEM_W / 2, -FT - G0, -FT + 40, 0, 0), xcyl(PAD_D / 2, -FT - G0 - PAD_T, -FT - G0, 0, 0)), 0.4),
            "rod": make("ENVELOPE M5 rod + jam nut", rod)}
    occs["body"].isGrounded = True
    app.activeViewport.fit()
    print("components:", [o.component.name for o in root.occurrences])

    # slider joints so the pusher and plunger can be dragged or animated over the stroke
    for name in ("pusher", "plunger"):
        o = occs[name]
        geo = adsk.fusion.JointGeometry.createByPoint(o.component.originConstructionPoint.createForAssemblyContext(o))
        inp = root.asBuiltJoints.createInput(o, occs["body"], geo)
        inp.setAsSliderJointMotion(adsk.fusion.JointDirections.XAxisJointDirection)
        j = root.asBuiltJoints.add(inp)
        j.name = "slide " + name
        lim = j.jointMotion.slideLimits
        lim.isMinimumValueEnabled, lim.minimumValue = True, -STROKE / 10
        lim.isMaximumValueEnabled, lim.maximumValue = True, 0.0
    for name in ("coupler", "servo", "syringe", "rod"):
        root.asBuiltJoints.add(root.asBuiltJoints.createInput(occs[name], occs["body"], None))
    em = des.exportManager
    for name in ("body", "pusher", "coupler"):
        em.execute(em.createSTEPExportOptions(f"{OUT_DIR}/{name}.step", occs[name].component))
    em.execute(em.createSTEPExportOptions(f"{OUT_DIR}/assembly.step", root))
    app.activeViewport.fit()
    print("joints added, STEP exported to", OUT_DIR)
