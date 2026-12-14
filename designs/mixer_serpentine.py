"""Mixer 2 of 3: meander, as long as fits the 75 x 25 mm body with 1 mm lands between passes for the film."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from chipbench import Channel, Chip
from prims import path_length, serpentine
import mixer_common as m

WALL, LEAD, AMP = 1.0, 2.0, 9.5


def mix_pts():
    span = m.OUT[0] - m.J[0]
    n = int((span - 2 * LEAD) // (m.W + WALL)) + 1           # most passes that fit
    return serpentine(m.J, m.OUT, span + 2 * (n - 1) * AMP, m.W, min_wall=WALL, lead=LEAD, max_amp=AMP)


def chip():
    pts = mix_pts()
    return Chip(name="mixer_serpentine", process="form_open", size=m.SIZE,
                channels=m.inlets() + [Channel(pts, m.W, m.D, "mix")],
                ports=m.ports(), expect=dict(m.EXPECT),
                notes=f"Meander, {path_length(pts):.0f} mm, 1 mm lands between passes. " + m.ASSUMED)
