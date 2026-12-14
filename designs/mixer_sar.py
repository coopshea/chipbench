"""Mixer 3 of 3: split-and-recombine, planar approximation.

A chain of 7 units. In each unit the channel splits into two arms of unequal length (4 mm straight,
10 mm detour) that recombine; the detours alternate sides. This is an UNBALANCED split-and-recombine:
the two streams rejoin with unequal flows, which folds the interface in one plane.

A true stacking split-and-recombine mixer needs channels on both faces of the chip joined by
through-holes, so the two halves can be laid on top of each other. The harness models one layer only,
so that version is not expressed here.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from chipbench import Channel, Chip
import mixer_common as m

UNITS, X0, SHORT, GAP, H = 7, 19.0, 4.0, 2.5, 3.0     # first split, short arm, link between units, detour height


def chip():
    y = m.J[1]
    ch = m.inlets() + [Channel([m.J, m.OUT], m.W, m.D, "mix")]     # the short arms and links lie on this line
    for i in range(UNITS):
        x = X0 + i * (SHORT + GAP)
        s = 1 if i % 2 == 0 else -1
        ch.append(Channel([(x, y), (x, y + s * H), (x + SHORT, y + s * H), (x + SHORT, y)], m.W, m.D, f"arm{i + 1}"))
    return Chip(name="mixer_sar", process="form_open", size=m.SIZE, channels=ch, ports=m.ports(),
                expect=dict(m.EXPECT),
                notes="Planar unbalanced split-and-recombine: 7 units, arms 4 mm and 10 mm. A true stacking "
                      "split-and-recombine needs channels on both faces joined by through-holes, which the "
                      "harness does not model yet. " + m.ASSUMED)
