"""Flow splitter, 3 : 1. One inlet, two outlets, open channels sealed with film (Form 4, form_open).

The two branches have the same square cross-section; the slow branch is three times as long as the
fast one (a meander), so three quarters of the flow is predicted to leave by the fast outlet.
The ratio is set by LENGTH, not cross-section: resistance goes with about the cube of depth, so a
print error in depth would swamp a cross-section design, while here it shifts both branches alike.

Bench test: one reservoir 60 mm above the outlets (kept low so the flow stays slow and orderly), collect each outlet for a timed minute, weigh both.

Assumed: water at 1 mPa.s; inlet tube 1 mm bore x 300 mm (it is upstream of the split, so it changes the
total flow, not the ratio); both outlets drip freely at the same height (unequal outlet tubes or heights
would change the ratio); bends are not modelled (the slow branch has many, at a Reynolds number under 10).
"""
from chipbench import Channel, Chip, Port
from prims import path_length, serpentine

W = D = 0.5          # mm, twice the assumed open-channel width limit
FAST = 56.0          # mm, fast branch length; the slow branch is 3x this
J = (18, 12.5)       # the split


def chip():
    fast = [J, (18, 19.5), (67, 19.5)]
    assert abs(path_length(fast) - FAST) < 1e-9
    lead_in = 5.0
    serp = serpentine((18, 7.5), (67, 7.5), 3 * FAST - lead_in, W, min_wall=1.0, lead=2.0, max_amp=4.5)
    slow = [J] + serp
    return Chip(
        name="flow_split", process="form_open", size=(75, 25, 4.0),
        channels=[Channel([(8, 12.5), J], W, D, "trunk"),
                  Channel(fast, W, D, "fast"),
                  Channel(slow, W, D, "slow")],
        ports=[Port((8, 12.5), "inlet", "in", dia=1.6, head_mm=60, tube_id_mm=1.0, tube_len_mm=300),
               Port((67, 19.5), "outlet", "out_fast", dia=1.6),
               Port((67, 7.5), "outlet", "out_slow", dia=1.6)],
        expect={"kind": "flow_split", "branches": ["fast", "slow"], "target_ratio": 3.0},
        notes="Split set by branch length (fast 56 mm, slow 168 mm, same 0.5 x 0.5 mm section). Predicted, not "
              "measured. Outlets must drip freely at the same height. Bends not modelled.",
    )
