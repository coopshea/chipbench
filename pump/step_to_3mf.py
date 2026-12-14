"""Turn the STEP parts exported from Fusion (pump/out/compact) into print-oriented 3MF files and
check each mesh.   uv run python pump/step_to_3mf.py"""
from pathlib import Path

import numpy as np
import trimesh
from build123d import Mesher, Pos, Rot, import_step

OUT = Path(__file__).parent / "out" / "compact"
# print orientation: body and coupler stand on their rear (-X) face, pusher prints as modelled
ROT = {"body": Rot(0, -90, 0), "coupler": Rot(0, -90, 0), "pusher": Rot(0, 0, 0)}
plate, x = Mesher(), 0.0
for n, r in ROT.items():
    s = import_step(str(OUT / f"{n}.step"))
    s = r * s
    bb = s.bounding_box()
    s = Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * s
    m = Mesher()
    m.add_shape(s, linear_deflection=0.02, angular_deflection=0.2)
    m.write(str(OUT / f"{n}.3mf"))
    v, t = Mesher().read(str(OUT / f"{n}.3mf"))[0].tessellate(0.05, 0.3)
    tm = trimesh.Trimesh(np.array([(p.X, p.Y, p.Z) for p in v]), np.array(t), process=True)
    sz = s.bounding_box().size
    placed = Pos(x, 0, 0) * s
    placed.label = n
    plate.add_shape(placed, linear_deflection=0.02, angular_deflection=0.2)
    x += sz.X + 8
    print(f"{n}: solids={len(s.solids())} volume={s.volume / 1000:.2f} cm3  print footprint {sz.X:.0f} x {sz.Y:.0f} mm, height {sz.Z:.0f} mm  "
          f"3mf watertight={tm.is_watertight} bodies={tm.body_count}")
plate.write(str(OUT / "syringe_driver_plate.3mf"))
print("syringe_driver_plate.3mf: all three parts side by side in print orientation")
