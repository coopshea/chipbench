"""Print-limit coupon for open channels sealed with film (Form 4, form_open).

Seven straight channels of square section, 0.2 to 0.8 mm, each with its own inlet and outlet.
After printing and washing, look at each under the microscope and push dyed water through it. The
narrowest that comes out clean and flows gives the real min_width / min_depth for form_open in process.yaml.

The 0.2 mm channel is below the assumed 0.25 mm width limit, so the check FAILS on it. That is the point
of the coupon: it brackets the assumed limit from both sides.
"""
from chipbench import Channel, Chip, Port

SIZES = [0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8]


def chip(x0=9.0, pitch=9.5, length=75.0):
    """Defaults give the 75 x 25 mm slide-size coupon. demo/chips/plate.py calls chip(5.25, 5.25, 42.0) for a
    shorter body carrying the same seven channels, so that everything fits one build plate."""
    ch, ports = [], []
    for i, s in enumerate(SIZES):
        x = x0 + i * pitch
        ch.append(Channel([(x, 5), (x, 20)], width=s, depth=s, name=f"c{s}"))
        ports += [Port((x, 5), "inlet", f"in{s}", dia=1.6), Port((x, 20), "outlet", f"out{s}", dia=1.6)]
    return Chip(name="coupon_open", process="form_open", size=(length, 25, 4.0), channels=ch, ports=ports,
                notes="Print-limit coupon, square channels 0.2 to 0.8 mm. The 0.2 mm channel is below the assumed "
                      "0.25 mm limit and is meant to fail the width check; nothing here is measured yet.")
