"""Mixer 1 of 3: straight run. Two inlets meet at a Y, then a straight channel to the outlet.
The baseline: only diffusion across the width mixes the two dyes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from chipbench import Channel, Chip
import mixer_common as m


def chip():
    return Chip(name="mixer_straight", process="form_open", size=m.SIZE,
                channels=m.inlets() + [Channel([m.J, m.OUT], m.W, m.D, "mix")],
                ports=m.ports(), expect=dict(m.EXPECT),
                notes="Straight run, 51 mm. Baseline: diffusion only. " + m.ASSUMED)
