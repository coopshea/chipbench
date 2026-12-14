"""Shared numbers for the three mixer chips, so they differ only in the path between the Y and the outlet."""
from chipbench import Channel, Port

W = D = 0.5              # mm, same cross-section on all three
HEAD = 100.0             # mm, both reservoirs, all three chips
A, B = (8, 6.5), (8, 18.5)
J = (16, 12.5)           # the Y
OUT = (67, 12.5)
SIZE = (75, 25, 4.0)


def inlets():
    return [Channel([A, J], W, D, "inA"), Channel([B, J], W, D, "inB")]


def ports():
    return [Port(A, "inlet", "A", dia=1.6, head_mm=HEAD, tube_id_mm=1.0, tube_len_mm=300),
            Port(B, "inlet", "B", dia=1.6, head_mm=HEAD, tube_id_mm=1.0, tube_len_mm=300),
            Port(OUT, "outlet", "out", dia=1.6)]


EXPECT = {"kind": "mixer", "channel": "mix"}
ASSUMED = ("Assumed: water-like dyes at 1 mPa.s, dye diffusivity 5e-10 m2/s, inlet tubes 1 mm bore x 300 mm, "
           "both reservoirs 100 mm above the outlet. Predicted, not measured. The three chips share heads, not "
           "flow rate, so they run at different speeds.")
