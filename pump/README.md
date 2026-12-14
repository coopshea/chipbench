# Servo syringe driver (10 mL, lead screw)

Status, 2026-12-13: designed in CAD and exported. **Nothing has been printed, assembled or run.**
The driver script has only been run with `--dry-run`. Every dimension of the syringe is a typical
value, not a measurement of your syringe.

![assembly](out/view_iso_full.png)

## Use this one: the compact version (built in Fusion, 2026-12-13)

Cooper asked for the smallest version: hold the barrel, hold the plunger, link to the motor. That is
`fusion_compact.py`, built in the open Fusion document through Fusion's own MCP server and exported
to `out/compact/`. The larger framed design described further down (`syringe_driver.py`, `out/*.3mf`)
is superseded; its numbers, wiring, driver and calibration sections still apply unchanged.

![compact](out/compact/fusion_iso_back.png)

| Part | Printed size | Volume | What it does |
|---|---|---|---|
| `out/compact/body.3mf` | 32 x 74 mm footprint, 22 mm tall | 15.3 cm3 | C-clamp for the barrel (one M3 x 25 pinch bolt and nut) and the servo plate, in one piece |
| `out/compact/pusher.3mf` | 43 x 45 mm, 21 mm tall | 16.4 cm3 | cradle for the thumb pad with an M3 clamp screw, two trapped M5 nuts 32 mm apart on the rod, corner gusset (Cooper's chamfer) |
| `out/compact/coupler.3mf` | 21 mm dia, 10 mm tall | 2.5 cm3 | bolts to the servo horn (4 x M3 x 12), locks the rod between two M5 nuts |

Rebuilt 2026-12-13 with Cooper's caliper measurements (pad 17.3 x 1.7, stem 13.9, flange 30 x 18.6,
gaps 15.5 and 74.4, M5 nut 7.6 x 3.5; flange thickness not measured). The pusher is now about
43 x 43 x 19 mm and 14.5 cm3. Open `out/compact/syringe_driver_plate_v2.3mf` in Bambu Studio: all
three parts, print orientation. The rod can stay at its full 250 mm; only the first 117 mm is used.

About 32 cm3 of plastic in total, against 138 cm3 for the framed design. The 3MF files are already
in print orientation (body and coupler stand on their rear face). No supports. PETG, 0.2 mm, 4 walls.

Hardware per channel: servo with horn, 4 M2x6 (kit), M5 rod cut to about 120 mm (half of a 250 mm
rod is right), 4 M5 nuts (one in the coupler, one jam nut behind it, two in the pusher), 4 M3x12,
1 M3x25 with nut (barrel pinch), 1 M3x8 to M3x12 with nut (thumb-pad clamp).

Assembly: lock the rod to the coupler with two nuts; push the servo horn through the plate hole from
the outlet side and fix with four M2 screws; bolt the coupler to the horn; drop two M5 nuts into the
pusher and thread it onto the rod. Lay the barrel in the clamp with the flange against the body's
rear face and the flange wings pointing up and down, snap the thumb pad into the pusher cradle, fit
and tighten the pinch bolt. Drop an M3 nut into the small pocket behind the pad and run an M3 screw
in from the back of the pusher until it presses the pad against the front lip: that takes out the
0.6 mm of end play in the cradle (about 100 uL of lost motion, calculated) and stops the pad lifting. The body has a flat underside to sit on the bench; there is no stand
clamp on this version (hold the body or the barrel in a lab-stand clamp).

What was checked, in Fusion, by boolean intersection: each part is one lump; no overlap between
pusher, body, coupler, rod, servo stand-in and syringe stand-in at 7 pusher positions across the
61 mm stroke. `out/compact/checks.txt` has the read-back of the exported files (one solid each,
watertight meshes). In the Fusion document the pusher and plunger have slider joints limited to the
stroke, so they can be dragged or animated. The document is unsaved.

What this version gives up, and the risks that follow:

- Revised 2026-12-13 after Cooper's edits in Fusion: the two pusher nuts are now 32 mm apart
  (was 14), which cuts the side load on each nut and the pusher's tilt play to under half
  (calculated: about 11 N per nut for a 15 N push, tilt play about 0.5 degrees for 0.15 mm thread
  play). There is still no guide rail.
- Nothing guides the pusher except the rod and the plunger itself. The push is 24.5 mm off the rod
  axis, so the pusher is levered against the rod threads (that is what the second nut is for) and
  the thumb pad takes a small side load. If flow is jerky, this is the first suspect.
- The pusher is kept from spinning only by the pad sitting in its cradle. With a right-hand thread
  the friction torque presses the cradle up into the pad while dispensing (my reasoning, untested);
  when drawing back it relies on the snap fit and the pad clamp screw.
- The servo shaft carries the whole axial load (estimated under 20 N).
- The servo plate is 2.6 mm thick because that is the gap between the horn and the servo case.
- To change the syringe you remove the pinch bolt.

To change a dimension: edit the constants at the top of `fusion_compact.py`, run it in a new Fusion
design (Utilities > Scripts, or through MCP), export, then `uv run python pump/step_to_3mf.py`.

## The earlier framed design: what it is

An STS3215 servo from the SO-101 kit turns an M5 threaded rod. A nut trapped in a printed pusher
rides the rod. The pusher holds the syringe's thumb pad, so it pushes and pulls. No stepper, no
extra electronics: the servo, its bus adapter and its power supply are the ones in the arm kit.

It is adapted from https://github.com/zlite/liquid-handler, which is a rack and pinion (a 17-tooth
gear on the same servo pushing a toothed bar on a 10 mL syringe). That repo has STL files and a
README only: no code, no bill of materials beyond "M3x10 bolts and nuts", and no licence file, so
none of its geometry is copied here. The servo, the syringe size and the idea are the same; the
gear and rack are replaced by the threaded rod, for the reason in the next section.

## The numbers

"Read" means taken from a source; "calc" means my arithmetic; "est" means my estimate.

| Quantity | Rack and pinion (repo) | M5 rod (this design) | Basis |
|---|---|---|---|
| Plunger travel per servo turn | 108.8 mm | 0.8 mm | calc: 17 teeth x 6.4 mm pitch measured from the repo's `gear.stl` and `rack.stl`; M5 coarse pitch |
| Servo counts per turn | 4096 | 4096 | read: [Waveshare ST3215 wiki](https://www.waveshare.com/wiki/ST3215_Servo) |
| Travel per count | 26.6 um | 0.195 um | calc |
| Volume per count, 10 mL syringe | 4.4 uL | 0.032 uL | calc, assuming a 14.5 mm bore (165 uL per mm); placeholder until calibrated |
| Counts per second at 5 uL/min | 0.019 (one per 53 s) | 2.6 | calc |
| Counts per second at 300 uL/min | 1.1 | 155 (2.3 rpm) | calc |
| Fastest refill of 61 mm stroke | seconds | about 1.7 min | calc from 45 rpm no-load at 12 V (read, same wiki) |
| Run time of 10 mL | | 33 min at 300 uL/min, 33 h at 5 uL/min | calc |

Smoothness: the motion is a staircase of single counts in both cases. With the rod each stair is
0.032 uL; at 300 uL/min they arrive 155 times a second and at 5 uL/min 2.6 times a second. Whether
the servo really resolves single counts is not known (its dead zone and gear slack may make the
real stair 2 to 4 counts, est.). Tubing and syringe compliance will smooth stairs of this size to
some degree that has not been measured.

Force: pushing 30 mPa.s oil at 300 uL/min through 30 mm of 0.25 x 0.56 mm channel plus 300 mm of
1 mm tubing needs about 10 kPa (calc), which is about 1.7 N on a 165 mm2 plunger. Seal friction of
a 10 mL syringe is a few newtons (est., not measured). The screw gives roughly 1500 N per N.m of
servo torque at 20 % thread efficiency (calc, est. efficiency), so force is not the limit; the
opposite is the risk. A jammed pusher can break printed parts, which is why `TORQUE_LIMIT` in
`pump.py` is set to 10 % and a following-error check stops a stalled channel.

Backlash: about 0.5 to 0.7 mm of lost motion when the direction reverses (nut pocket, thread play,
flange slot; est.), which is 80 to 115 uL. It does not matter while a run goes one way. After a
refill, prime until liquid moves before starting a run.

Is a hobby servo good enough? For holding the oil-to-water ratio steady with the camera loop
correcting slow drift, the arithmetic allows it. It is not a substitute for a real syringe pump on
absolute accuracy, and the lowest flows (under about 20 uL/min on a 10 mL syringe) are where
plunger stick-slip is most likely to show as pulsing. If that happens, a 3 mL or 1 mL syringe moves
the plunger about 3 or 10 times faster for the same flow (0.01 or 0.003 uL per count, calc), but
this frame is sized for the 10 mL barrel and would need its syringe parameters changed and a
reprint.

## What to print

Files are in `out/`. STEP and 3MF for each part; `assembly.step` holds the parts plus simple
stand-in solids for the servo, syringe and rod (labelled `ENVELOPE_...`, not for printing).

| File | Quantity per channel | Orientation | Notes |
|---|---|---|---|
| `frame.3mf` | 1 | as exported, base on the bed | 174 x 93 x 58 mm. The long print (probably several hours; check the slicer) |
| `pusher.3mf` | 1 | as exported, flat face down | 15 % infill is enough |
| `coupler.3mf` | 1 | as exported, hex pocket facing up | 100 % infill |

Settings: PETG preferred (PLA is acceptable), 0.2 mm layers, 4 walls, 25 % infill for the frame,
no supports. The horizontal holes (22 mm servo-horn hole, rod-clamp bore) are plain circles and will
sag slightly at the top; ream or file if the horn or stand rod does not pass. Sliding clearance is
0.25 mm per side (`fit`).

To rebuild after measuring:

    uv run python pump/syringe_driver.py --set barrel_od=16.2 --set gap_empty=11 --set rod_clamp_d=12.7
    uv run python pump/render.py

The first command rebuilds, re-exports and re-runs the geometry checks (`out/checks.txt`). All
parameters are listed at the top of `syringe_driver.py` and at the bottom of `checks.txt`.

## Measure before printing (calipers)

| Parameter | Default | What to measure |
|---|---|---|
| `barrel_od` | 16.5 | barrel outside diameter |
| `flange_w`, `flange_minor`, `flange_t` | 31, 21, 2.0 | flange long width, short width, thickness |
| `pad_d`, `pad_t` | 21, 2.0 | thumb-pad diameter and thickness |
| `stem_w` | 13.5 | plunger stem, widest across the ribs |
| `gap_empty`, `gap_full` | 12, 73 | flange rear face to thumb-pad front face, plunger at 0 mL and at 10 mL |
| `rod_clamp_d` | 12.0 | lab-stand rod diameter |
| `nut_af`, `nut_h` | 8.0, 4.0 | your M5 nuts, across flats and height |

Also check on the servo: that the four horn holes take an M3 screw, and whether anything (the
centre screw head) stands more than 2.5 mm above the horn face.

## Parts

From the SO-101 kit, per channel: one STS3215 servo with its round metal horn and centre screw
fitted, four M2x6 screws (the ones that hold servos into the arm), one 3-pin servo cable. Shared:
the bus adapter board, its power supply, the USB-C cable. Use the supply that came with the kit;
there are 7.4 V and 12 V servo versions and the driver does not care which, but the supply must
match the servos.

Generic fasteners, per channel:

- M5 threaded rod, 100 to 125 mm. One of your 250 mm rods cut in half makes two. The length is not
  critical; extra length sticks out of the notch in the end wall.
- 3 M5 nuts, 1 M5 washer
- 4 M3 x 12 screws (coupler to horn). Length matters: the coupler is 9.5 mm thick and the screw may
  enter the horn by 2.5 mm at most before it touches the servo case. For other lengths set
  `horn_screw_len` and reprint the coupler, or add washers under the heads.
- 2 M4 x 20 screws and 2 M4 nuts (lab-stand rod clamp; only if you use the clamp)
- A little grease for the rod and the pusher's sliding faces

Nothing needs to be bought if the M5 nuts and M3x12 screws are in your fastener stock.

## Assembly

1. Thread one M5 nut about 6 mm onto one end of the rod. Push that end through the coupler from
   its flat face so the nut drops into the hex pocket, rod end flush with the nut. Thread a second
   nut on from the other side and tighten it against the coupler's flat face. The coupler is now
   locked to the rod.
2. Slide the washer onto the rod, then pass the rod's free end through the hole in the thrust pier
   (the block just behind the servo wall) from the servo side.
3. Drop the third M5 nut into the pusher's slot, set the pusher between the guide walls with its
   thumb-pad slot toward the syringe, and turn the rod by hand to thread it through the pusher nut.
4. Push the servo, horn first, through the 22 mm hole from the outlet end, until it sits against
   the wall and on the pedestal between the two cheeks. The long part of the servo body points up.
   Fix it with four M2x6 screws through the wall (the upper pair are slots).
5. Bolt the coupler to the horn with four M3x12 screws.
6. Wire it (next section), then use `prime` to jog the pusher until the thumb-pad slot lines up.
7. Load the syringe from above with the flange wings pointing up and down: flange into the slot
   between the two walls, thumb pad into the pusher slot, barrel pressed into the snap saddle. To
   unload, lift it out. No tools.

Mounting: the base has four 4.5 x 10 mm slots for M3 or M4 screws and a 12 mm lip on each long side
for a bench clamp. For the lab stand, slide the clamp block over the rod and tighten the two M4
screws (nuts drop into the slots on top of the block). The syringe is then parallel to the rod, so
on an upright rod it hangs outlet down or up. The outlet overhangs the end of the base by about
35 mm so a Luer fitting and tube go straight on.

## Wiring and servo IDs

Servo cable from the servo to the bus adapter (servos daisy-chain: second servo plugs into the
first). Power supply into the adapter. USB-C from the adapter to the Mac. On a Waveshare adapter
both jumpers go on the B (USB) position ([LeRobot SO-101 guide](https://huggingface.co/docs/lerobot/so101)).

New servos answer on ID 1 at 1,000,000 baud (read, Waveshare wiki). The driver expects ID 1 for
channel 0 (water) and ID 2 for channel 1 (oil). With only the second servo connected:

    uv run --with pyserial python pump/pump.py scan
    uv run --with pyserial python pump/pump.py set-id 1 2

If you take servos out of an assembled arm they already have IDs 1 to 6; use any two and edit
`servo_id` in `CHANNELS` at the top of `pump.py`. The driver switches the servo to step mode and
clears its angle limits in the servo's memory. To put the servo back in the arm, re-run LeRobot's
motor setup and calibration for that joint.

## First run

    uv run --with pyserial python pump/pump.py --dry-run flow 0 100 --seconds 3   # see what it would send
    uv run --with pyserial python pump/pump.py home 0 --ml 5       # pusher mid-travel, no syringe loaded
    uv run --with pyserial python pump/pump.py prime 0 100         # watch which way the pusher moves

If `prime` with a positive number moves the pusher away from the outlet, set that channel's
`direction` to -1. If the pusher does not move, or runs on without stopping, step mode is not
behaving as assumed: set `CONTROL = "velocity"` in `pump.py` and try again. Then load a syringe,
read its volume off the barrel and run `home` with that value. Soft limits stop a channel at
0.3 mL and at 10 mL.

## Calibration with the 0.01 g scale

1. Fill the syringe with water, load it, run `home`, attach the tube and prime until water drips.
2. Tare a cup on the scale with the tube end in it (not touching the liquid surface).
3. `uv run --with pyserial python pump/pump.py flow 0 300 --seconds 300` (commands 1500 uL).
4. Read the mass. Water is 0.998 g per mL, so uL = grams x 1002.
5. New `ul_per_count` = old `ul_per_count` x (measured uL / 1500). Put it in `CHANNELS`.
6. Repeat once to confirm, then repeat at 30 uL/min for 10 minutes (300 uL, 0.30 g: the scale
   resolves this to about 3 %) to see whether the low end holds.

For the oil channel use the oil's own density (weigh 5 mL from a syringe to get it).

## Using it from the camera loop

`pump.make_rig(pumps)` returns an object with the same calls as `loop/rig.py` (`set_pumps`, `wait`,
`frame`, `frame_pair`, `observe`, `set_mode`), with water on channel 0 and oil on channel 1. It
borrows the camera code from `rig.SerialRig`, which is itself an untested stub. `loop/` was not
modified, so `loop/cli.py` does not know about it yet.

## Open risks

- Nothing is built. Fits, print quality of the 2.6 mm servo wall and the snap saddle are unknown.
- Step mode (servo operating mode 3) is described by Feetech as relative stepping
  ([Feetech note](https://www.feetechrc.com/en/2020-05-13_56655.html)); the exact register
  behaviour, including how the position reading wraps, was not found in documentation and is
  assumed. The `velocity` fallback is also untested.
- Register addresses come from LeRobot's control table (tag v0.3.3,
  `src/lerobot/motors/feetech/tables.py`), not from a Feetech datasheet.
- Which servo face carries the mounting holes at 29.0 versus 32.8 mm is taken from the SO-ARM100
  CAD; the slots cover both.
- The pusher is pushed off-centre (the screw is 26.5 mm from the syringe axis), so it presses on the
  guide walls. Grease them. If it binds or chatters, that shows up as uneven flow.
- The servo output shaft carries the rod's axial load when the washer is not touching the pier.
  The load is small in normal use (est. under 20 N), but it is not a rated use of the servo.
- Thread quality of hardware-store rod varies; a bent rod makes the flow vary once per turn (every
  26 s at 300 uL/min).
- Syringe stick-slip at very low plunger speeds is a property of the syringe and affects any pump.
