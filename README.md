# chipbench

3D-printed microfluidic chips, a servo syringe pump printed in an afternoon, and a USB microscope watching the flow.
The goal is a physical experiment an AI can watch and control. This repo is the working folder: design code, CAD,
parts lists, and the data and video from the first run.

![printed chips](media/printed_plate.jpg)

**Video of the first run (70 s, silent):** [media/mixing_run_720p.mp4](media/mixing_run_720p.mp4)

## Where things stand (2026-12-13)

- **Pump:** an STS3215 servo (from an SO-101 arm kit) turns an M5 threaded rod that pushes a 10 mL syringe. Three printed
  parts. Built and run once.
- **Chips:** five designs printed on one plate (Formlabs Form 4, clear resin). One, the serpentine mixer, has been run.
- **First run:** the pump pushed blue-dyed water through the mixer chip while yellow was pushed in by hand, three times.
  A USB microscope recorded it and the colour was analysed afterwards.
- **What the run showed:** the three pushes are clear in the colour trace, in timing and shape.
- **What it did not show:** volume. The colour method recovered 0.77 mL of the 1.8 mL of yellow used. The pump delivered
  about 1.3 mL against 1.55 mL commanded.
- **Not done yet:** nothing was closed-loop. No AI adjusted anything in response to the camera. Pump accuracy and
  repeatability have not been measured. Four of the five chips are untested.

![bench](media/bench.jpg)

## What is here

| Path | What it is |
|---|---|
| `pump/` | The syringe pump: `README.md` (design, numbers, assembly), `pump.py` (driver), `fusion_compact.py` (CAD script for Fusion), `assembly_guide.html` |
| `pump/out/compact/` | **Print these:** `body`, `pusher`, `coupler` as STEP and 3MF, plus `syringe_driver_plate_v2.3mf` with all three in print orientation |
| `BOM.md` | Bench kit: microscope, light pad, syringes, tubing, fittings, dyes, with what to check on each listing |
| `chipbench.py`, `prims.py`, `implicit.py` | Chip design harness: a chip as channels and ports, print-limit checks, flow prediction, STEP and STL export |
| `designs/`, `plate2.py`, `plate3.py` | Chip designs and the multi-chip build plates |
| `out/plate3/` | **The printed plate:** `plate3.3mf`, `plate3.step`, one STEP per chip and lid, `viewer.html` (3D viewer) |
| `out/` | CAD output for every other design |
| `measure.py`, `score.py` | Measurement from microscope images; scoring a design from its solid |
| `data/mixing_run_2026-12-13/` | Colour time series, pump log and analysis plot from the first run |
| `research/` | Notes on which chip tests are worth running at home (nothing in them has been built) |
| `media/` | Video and stills |
| `HARNESS.md` | Original short readme for the design harness |

## Pump parts, per channel

| Part | Qty | Note |
|---|---|---|
| STS3215 serial bus servo with horn | 1 | plus the bus adapter and 12 V supply from the arm kit |
| M5 threaded rod, about 120 mm | 1 | half of a 250 mm rod |
| M5 nuts | 4 | |
| M3 x 12 screws | 4 | coupler to servo horn |
| M3 x 25 screw and nut | 1 | barrel clamp |
| M3 x 8 to 12 screw and nut | 1 | thumb-pad clamp |
| M2 x 6 screws | 4 | from the servo kit |
| 10 mL Luer-lock syringe | 1 | dimensions in `pump/fusion_compact.py` are for one specific syringe; measure yours |
| Printed parts | 3 | about 32 cm3 of PETG in total (calculated) |

`pump/README.md` was written before the first build and still says nothing has been printed; the design details in it
are current.

![pump](media/pump_filling.jpg)

## Running the code

    uv sync
    uv run chipbench.py check designs/ref_tjunction.py
    uv run python pump/pump.py --help

## The loop this is heading toward

![loop](media/loop.jpg)

Solid arrows ran on 2026-12-13. Dashed arrows are not built.

## Questions I am curious about

- Which microfluidic uses benefit from this approach, given the limits of a hobby resin printer?
- What would someone at home want from liquid handling: cells under shear, small batches of food, something else?
- What is the cheapest liquid handler that is accurate enough?

Not in this repo: the raw microscope frames (2 GB) and phone footage. No licence has been chosen yet.
