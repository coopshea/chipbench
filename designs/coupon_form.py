"""Print-limit coupon. Seven straight enclosed channels, 0.3 to 1.2 mm square, each with its own ports.

After printing and washing, push dyed water through each one. The narrowest that flows is the real
min_width for form_enclosed in process.yaml. The check is expected to fail on the channels below
the assumed limit; that is the point of the coupon.
"""
from chipbench import Channel, Chip, Port

SIZES = [0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2]


def chip():
    ch, ports = [], []
    for i, s in enumerate(SIZES):
        y = 4 + i * 5.5
        ch.append(Channel([(6, y), (44, y)], width=s, depth=s, name=f"c{s}"))
        ports += [Port((6, y), "inlet", f"in{s}", dia=1.6), Port((44, y), "outlet", f"out{s}", dia=1.6)]
    return Chip(name="coupon_form", process="form_enclosed", size=(50, 41, 3.5), roof=0.6, channels=ch, ports=ports)
