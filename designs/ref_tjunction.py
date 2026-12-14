"""Reference design, written by the harness author as a pipeline test. T-junction droplet maker.

Water (dyed) is pushed sideways into a stream of mineral oil + Span 80. Oil wets the wall, so the
water breaks into plugs. Gravity drive: each reservoir hangs above the outlet by `head_mm`.
"""
from chipbench import Channel, Chip, Port

OIL = 30.0  # mPa.s, light mineral oil at room temperature (assumed)


def chip():
    y = 12.5
    return Chip(
        name="ref_tjunction", process="form_enclosed", size=(60, 25, 4.0), roof=0.6,
        channels=[
            Channel([(8, y), (52, y)], width=0.8, depth=0.8, name="main", mu_mPas=OIL),
            Channel([(20, 5), (20, y)], width=0.6, depth=0.8, name="side", mu_mPas=1.0),
        ],
        ports=[
            Port((8, y), "inlet", "oil", dia=1.6, head_mm=300, mu_mPas=OIL, rho=850, tube_id_mm=0.8, tube_len_mm=300),
            Port((20, 5), "inlet", "water", dia=1.6, head_mm=60, tube_id_mm=0.8, tube_len_mm=300),
            Port((52, y), "outlet", "out", dia=1.6),
        ],
        expect={"kind": "droplet_tjunction", "disperse": "side", "continuous": "main", "gamma_mN_m": 5.0},
    )
