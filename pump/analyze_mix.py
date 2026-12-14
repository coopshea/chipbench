"""Blue/yellow mixing run: estimate the yellow share of the stream over time from the recording, then the
hand-pushed yellow flow.   uv run python pump/analyze_mix.py <recording folder> <blue_ml_used> <yellow_ml_used>"""
import sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

R = Path(sys.argv[1]); blue_used, yellow_used = float(sys.argv[2]) * 1000, float(sys.argv[3]) * 1000
fr = np.loadtxt(R / "frames.csv", delimiter=",")
ids, ft = fr[:, 0].astype(int), fr[:, 1]
log = [l.strip().split(",") for l in open(R / "pump_log.csv") if l[0].isdigit()]
pt = np.array([float(r[0]) for r in log]); pq = np.array([float(r[1]) for r in log])
load = lambda i: cv2.imread(str(R / f"f_{i:06d}.jpg")).astype(np.float32)

sel = np.arange(0, len(ids), 5)                                   # 5 frames per second
a, b = load(ids[sel[5]]), load(ids[sel[-1]])
diff = np.abs(a - b).sum(axis=2)
ch = (diff > np.percentile(diff, 88)).astype(np.uint8)
chm = cv2.erode(cv2.dilate(ch, np.ones((9, 9), np.uint8)), np.ones((17, 17), np.uint8)) > 0
bg = ~(cv2.dilate(ch, np.ones((25, 25), np.uint8)) > 0)
for m in (chm, bg):
    m[:, :60] = False; m[:, -220:] = False
T, C, B = [], [], []
for k in sel:
    im = load(ids[k]); T.append(ft[k]); C.append(im[chm].mean(axis=0)); B.append(im[bg].mean(axis=0))
T, C, B = np.array(T), np.array(C), np.array(B)
A = -np.log(np.clip(C / B, 1e-3, None))                           # absorbance per colour channel (B, G, R), background-normalised
A -= np.median(A[: 5 * 60], axis=0)                               # zero = empty channel (first minute)
t = T - pt[0]                                                     # seconds since the pump started
aR, aB = A[:, 2], A[:, 0]                                         # red absorbance follows blue dye; blue absorbance follows yellow dye
sm = lambda v, n=25: np.convolve(v, np.ones(n) / n, mode="same")
aR, aB = sm(aR), sm(aB)
# pure-blue reference: the plateau after blue fills and before any yellow shows
pure_blue = (aR > 0.8 * np.percentile(aR, 99)) & (aB < 0.25 * np.percentile(aB, 99))
aR0 = np.median(aR[pure_blue]); aB_in_blue = np.median(aB[pure_blue])
aBy = aB - aB_in_blue * (aR / aR0)                                # remove the blue dye's own small blue-light absorbance
aB0 = np.percentile(aBy, 99.5)                                    # strongest yellow seen, taken as undiluted yellow
xb, xy = np.clip(aR / aR0, 0, 1.2), np.clip(aBy / aB0, 0, 1.2)
frac_y = np.clip(xy / np.maximum(xb + xy, 1e-6), 0, 1)            # yellow share of the stream at the camera
filled = (xb + xy) > 0.4
qb_cmd = np.interp(T, pt, pq, left=0, right=0)
k = blue_used / np.trapezoid(qb_cmd / 60, T)                      # scale the commanded blue flow to the measured blue volume
qb = qb_cmd * k
ratio = np.where(filled, frac_y / np.clip(1 - frac_y, 0.05, None), 0)
qy = qb * ratio                                                   # yellow flow implied by the colour ratio and the blue flow
vy = np.trapezoid(qy / 60, T)
print(f"pure-blue red absorbance {aR0:.3f}; strongest yellow blue-absorbance {aB0:.3f}; sum of shares in filled frames: median {np.median((xb + xy)[filled]):.2f}")
print(f"blue: commanded {np.trapezoid(qb_cmd / 60, T):.0f} ul, measured {blue_used:.0f} ul -> scale {k:.2f}")
print(f"yellow implied by colour x blue flow: {vy:.0f} ul; measured {yellow_used:.0f} ul; ratio {vy / yellow_used:.2f}")
first_y = t[np.argmax(xy > 0.15)]
print(f"blue first seen at camera: {t[np.argmax(xb > 0.5)]:.0f} s after pump start; yellow first seen: {first_y:.0f} s")
ywin = (t >= first_y)
print(f"while yellow was present ({t[-1] - first_y:.0f} s): yellow share mean {frac_y[ywin].mean():.2f}, 10th-90th pct {np.percentile(frac_y[ywin], 10):.2f}-{np.percentile(frac_y[ywin], 90):.2f}; time with yellow share > 0.9: {(frac_y[ywin] > 0.9).mean() * 100:.0f} %")
qy_scaled = qy * (yellow_used / vy) if vy > 0 else qy
np.savetxt(R / "mix_timeseries.csv", np.c_[t, xb, xy, frac_y, qb, qy, qy_scaled], delimiter=",", fmt="%.4f",
           header="t_s,blue_strength,yellow_strength,yellow_share,blue_flow_ul_min_scaled,yellow_flow_ul_min_from_ratio,yellow_flow_ul_min_scaled_to_total", comments="")
fig, ax = plt.subplots(3, 1, figsize=(10, 8.5), sharex=True)
ax[0].plot(t, xb, color="#1f6fd0", label="blue dye strength (1 = undiluted)"); ax[0].plot(t, xy, color="#c79a00", label="yellow dye strength (1 = strongest seen)")
ax[0].set_ylabel("relative strength"); ax[0].legend(loc="upper left", frameon=False)
ax[1].fill_between(t, 0, frac_y, where=filled, color="#c79a00", alpha=0.6); ax[1].set_ylabel("yellow share of stream"); ax[1].set_ylim(0, 1)
ax[2].step(t, qb_cmd, where="post", color="#1f6fd0", lw=1, ls=":", label="blue, commanded"); ax[2].plot(t, qb, color="#1f6fd0", label=f"blue, scaled to {blue_used / 1000:.1f} mL used")
ax[2].plot(t, qy_scaled, color="#c79a00", label=f"yellow by hand, inferred (scaled to {yellow_used / 1000:.1f} mL used)")
ax[2].set_ylabel("flow, uL/min"); ax[2].set_xlabel("seconds since the pump started"); ax[2].legend(loc="upper left", frameon=False)
ax[2].set_ylim(0, min(np.percentile(qy_scaled, 99.5) * 1.2 + 50, 3000))
ax[0].set_title("Blue (pump) and yellow (by hand) at the camera, from the microscope recording")
fig.tight_layout(); fig.savefig(R / "mix_analysis.png", dpi=130)
print("wrote", R / "mix_analysis.png")
