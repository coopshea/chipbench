"""T-junction droplet maker, oil in water. Open channels sealed with film (Form 4, form_open).

The MAIN channel carries water with polysorbate 80 (1 mPa.s, the continuous phase). The SIDE channel
pushes mineral oil (30 mPa.s) into it; the water pinches the oil off into droplets.

Started from the best design of the explorer search (main 0.3, side 0.25, depth 0.4, heads 100 / 60,
open channels), which was for water in oil. With the liquids swapped that design predicts 0.41 mm
droplets, capillary number 0.012 and oil pushed back by the water. Changes: main width 0.3 to 0.35 mm,
water reservoir 60 mm, oil reservoir 250 mm. Side width 0.25 and depth 0.4 are kept.

Assumed: interfacial tension 5 mN/m (mineral oil against water with polysorbate 80 above its critical
micelle concentration; not measured; a higher real value lowers the capillary number further).
Mineral oil 30 mPa.s, 850 kg/m3. Tubes 1 mm bore x 300 mm on both inlets. The water must wet the resin
and the film better than the oil does for oil droplets to form; that is not modelled.
"""
from chipbench import Channel, Chip, Port

OIL, WATER = 30.0, 1.0   # mPa.s
GAMMA = 5.0              # mN/m, assumed


def chip():
    y, xj = 12.5, 25
    return Chip(
        name="droplet_ow", process="form_open", size=(75, 25, 4.0),
        channels=[Channel([(8, y), (67, y)], width=0.35, depth=0.4, name="main", mu_mPas=WATER),
                  Channel([(xj, 5), (xj, y)], width=0.25, depth=0.4, name="side", mu_mPas=OIL)],
        ports=[Port((8, y), "inlet", "water", dia=1.6, head_mm=60, mu_mPas=WATER, tube_id_mm=1.0, tube_len_mm=300),
               Port((xj, 5), "inlet", "oil", dia=1.6, head_mm=250, mu_mPas=OIL, rho=850, tube_id_mm=1.0, tube_len_mm=300),
               Port((67, y), "outlet", "out", dia=1.6)],
        expect={"kind": "droplet_tjunction", "disperse": "side", "continuous": "main", "gamma_mN_m": GAMMA},
        notes="Oil in water: main = water + polysorbate 80 (1 mPa.s), side = mineral oil (30 mPa.s). Interfacial "
              "tension assumed 5 mN/m. Water head 60 mm, oil head 250 mm. Predicted, not measured.",
    )
