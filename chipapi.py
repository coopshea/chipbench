"""chipapi: the whole design tool in four calls, built for an AI agent to script against.

    from chipapi import evaluate, sweep, best, export

    r = evaluate({"process": "form_open", "main_w": 0.35, "side_w": 0.25, "depth": 0.4,
                  "water_head": 60, "oil_head": 250})
    r["droplet_mm"], r["ok"], r["problems"]

    results = sweep({"main_w": [0.25, 0.3, 0.35, 0.4], "depth": [0.2, 0.3, 0.4],
                     "water_head": range(20, 201, 20), "oil_head": range(50, 601, 50)},
                    base={"process": "form_open", "side_w": 0.25})     # every combination, on all cores
    winner = best(results, target_mm=0.50)
    export(winner["design"], "my_chip")                                 # STL + STEP + chip.json in out/my_chip/

One chip family for now: a T-junction that makes oil droplets in soapy water (the family printed for the
bench test). A design is six numbers:
    process      "form_open" (channels on top, sealed with film) or "form_enclosed" (channels buried)
    main_w       main channel width, mm (carries water)
    side_w       side channel width, mm (carries oil)
    depth        channel depth, mm
    water_head   height of the water reservoir above the outlet, mm
    oil_head     height of the oil reservoir above the outlet, mm

evaluate() returns:
    droplet_mm   predicted droplet diameter (sphere of the same volume as the plug)
    rate_hz      predicted droplets per second
    ca           capillary number of the water stream; the size rule holds only under 0.01
    backflow     True if liquid is pushed back up an inlet (then there are no droplets)
    problems     list of plain-language reasons the design cannot be printed or trusted (empty = fine)
    ok           True when problems is empty
    design       the design you passed in

Everything is a prediction from a simple model (laminar pipe resistances, the Garstecki squeezing rule,
assumed print limits in process.yaml). Nothing here has been printed or measured.
"""
from __future__ import annotations

import itertools
import os
from concurrent.futures import ProcessPoolExecutor

from chipbench import Channel, Chip, Port, check, predict, solve_flow

WATER, OIL, GAMMA = 1.0, 30.0, 5.0     # mPa.s, mPa.s, mN/m (assumed)
DEFAULT = {"process": "form_open", "main_w": 0.35, "side_w": 0.25, "depth": 0.4, "water_head": 60, "oil_head": 250}


def _chip(d, name="chip"):
    y, xj = 12.5, 25
    return Chip(name=name, process=d["process"], size=(75, 25, 4.0), roof=0.6,
                channels=[Channel([(8, y), (67, y)], d["main_w"], d["depth"], "main", mu_mPas=WATER),
                          Channel([(xj, 5), (xj, y)], d["side_w"], d["depth"], "side", mu_mPas=OIL)],
                ports=[Port((8, y), "inlet", "water", head_mm=d["water_head"], mu_mPas=WATER, rho=1000, tube_id_mm=1.0, tube_len_mm=300),
                       Port((xj, 5), "inlet", "oil", head_mm=d["oil_head"], mu_mPas=OIL, rho=850, tube_id_mm=1.0, tube_len_mm=300),
                       Port((67, y), "outlet", "out")],
                expect={"kind": "droplet_tjunction", "disperse": "side", "continuous": "main", "gamma_mN_m": GAMMA})


def evaluate(design: dict) -> dict:
    d = {**DEFAULT, **design}
    chip = _chip(d)
    problems = [c["check"] + ": " + c["detail"] for c in check(chip) if not c["pass"]]
    pr = predict(chip, solve_flow(chip))
    if pr["backflow"]:
        problems.append("flow runs backward up an inlet")
    elif pr["Ca"] >= 0.01:
        problems.append(f"water too fast for the size rule (Ca {pr['Ca']:.4f}, limit 0.01)")
    return {"design": d, "droplet_mm": float(pr["equiv_sphere_dia_mm"]), "rate_hz": float(pr["drops_per_s"]),
            "ca": float(pr["Ca"]), "backflow": bool(pr["backflow"]), "problems": problems, "ok": not problems}


def sweep(grid: dict, base: dict | None = None, workers: int | None = None) -> list:
    """Evaluate every combination of the values in `grid` (a dict of lists), in parallel."""
    keys = list(grid)
    designs = [{**(base or {}), **dict(zip(keys, combo))} for combo in itertools.product(*[list(grid[k]) for k in keys])]
    workers = workers or os.cpu_count()
    if len(designs) < 64 or workers == 1:
        return [evaluate(d) for d in designs]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(evaluate, designs, chunksize=max(1, len(designs) // (workers * 8))))


def best(results: list, target_mm: float = 0.50) -> dict | None:
    """The printable, trustworthy result closest to the target droplet size."""
    good = [r for r in results if r["ok"]]
    return min(good, key=lambda r: abs(r["droplet_mm"] - target_mm)) if good else None


def export(design: dict, name: str) -> dict:
    """Write STL, STEP and chip.json for a design to out/<name>/ and return the paths."""
    import json
    from pathlib import Path
    from build123d import export_step, export_stl
    from chipbench import HERE, build_solid, chip_json
    d = {**DEFAULT, **design}
    chip = _chip(d, name)
    out = Path(HERE) / "out" / name
    out.mkdir(parents=True, exist_ok=True)
    part = build_solid(chip)
    export_stl(part, str(out / "chip.stl"), tolerance=0.01, angular_tolerance=0.1)
    export_step(part, str(out / "chip.step"))
    flows = solve_flow(chip)
    (out / "chip.json").write_text(json.dumps(chip_json(chip, flows, predict(chip, flows)), default=float))
    return {"stl": str(out / "chip.stl"), "step": str(out / "chip.step"), "json": str(out / "chip.json")}


if __name__ == "__main__":
    import time
    r = evaluate(DEFAULT)
    print("print design:", round(r["droplet_mm"], 4), "mm, ok:", r["ok"])
    grid = {"process": ["form_open", "form_enclosed"], "main_w": [0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.8, 1.0],
            "side_w": [0.25, 0.3, 0.4, 0.5, 0.6], "depth": [0.2, 0.3, 0.4, 0.5, 0.6, 0.8],
            "water_head": list(range(20, 201, 20)), "oil_head": list(range(50, 601, 50))}
    n = 1
    for v in grid.values():
        n *= len(v)
    t = time.time(); one = [evaluate({"main_w": 0.3 + i * 1e-4}) for i in range(200)]; t1 = (time.time() - t) / 200
    t = time.time(); res = sweep(grid); dt = time.time() - t
    w = best(res)
    print(f"{n} designs in {dt:.1f} s on {os.cpu_count()} cores ({n / dt:.0f} per second; one core: {1 / t1:.0f} per second)")
    print("ok designs:", sum(r["ok"] for r in res), " best:", round(w["droplet_mm"], 4), "mm", {k: w["design"][k] for k in DEFAULT})
