"""Measure what a chip made, from microscope or phone images. Classical image processing only:
no model looks at the picture, so the numbers do not depend on Claude's judgement.

  uv run measure.py scale ruler.jpg --pitch-um 100          # stage micrometer -> um per pixel
  uv run measure.py droplets drops.jpg --um-per-px 4.2      # diameters, mean, CV
  uv run measure.py width stream.jpg --um-per-px 4.2        # width of a dark band (channel or dyed stream)
  uv run measure.py selftest                                # synthetic images with known answers

Each command writes an annotated copy next to the image (*_measured.png) and prints JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np


def _gray(path):
    img = cv2.imread(str(path))
    if img is None:
        sys.exit(f"cannot read {path}")
    return img, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def scale(path, pitch_um):
    """Line pitch of a stage micrometer by autocorrelation of the mean row profile.
    Rotate the image so the ruler lines are vertical."""
    _, g = _gray(path)
    prof = g.mean(axis=0).astype(float)
    prof -= np.convolve(prof, np.ones(101) / 101, mode="same")  # remove lighting slope
    ac = np.correlate(prof, prof, mode="full")[len(prof) - 1:]
    ac /= ac[0]
    lo = 3
    while lo < len(ac) - 1 and ac[lo] > ac[lo + 1]:
        lo += 1                                    # walk down off the zero-lag peak
    hi = min(len(ac) - 1, len(prof) // 2)
    if lo >= hi:
        sys.exit("no repeating lines found")
    first = lo + int(np.argmax(ac[lo:hi]))
    # refine with the highest multiple of the first peak that is still strong
    best, k = first, 1
    for m in range(2, 40):
        c = m * first
        if c + 3 >= hi:
            break
        j = c - 3 + int(np.argmax(ac[c - 3:c + 4]))
        if ac[j] < 0.3:
            break
        best, k = j, m
    px = best / k
    return {"pitch_px": px, "um_per_px": pitch_um / px, "peak_correlation": float(ac[first]),
            "note": "peak_correlation below about 0.5 means the lines were not found cleanly"}


def droplets(path, um_per_px, min_um=20, max_um=5000, dark=None):
    img, g = _gray(path)
    g = cv2.GaussianBlur(g, (5, 5), 0)
    _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if dark is None:
        dark = (bw == 0).mean() < 0.5   # droplets are the minority phase
    if dark:
        bw = 255 - bw
    # fill ring-shaped droplets (bright centre, dark rim)
    ff = bw.copy()
    mask = np.zeros((bw.shape[0] + 2, bw.shape[1] + 2), np.uint8)
    cv2.floodFill(ff, mask, (0, 0), 255)
    bw = bw | (255 - ff)
    cnts, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    h, w = g.shape
    dia, kept, rejected = [], [], 0
    for c in cnts:
        a = cv2.contourArea(c)
        p = cv2.arcLength(c, True)
        if a < 20 or p == 0:
            continue
        d = 2 * np.sqrt(a / np.pi) * um_per_px
        x, y, bwid, bh = cv2.boundingRect(c)
        circ = 4 * np.pi * a / p ** 2
        if not (min_um <= d <= max_um):
            continue
        if x <= 1 or y <= 1 or x + bwid >= w - 1 or y + bh >= h - 1 or circ < 0.8:
            rejected += 1   # cut by the frame, touching another droplet, or not round
            continue
        dia.append(d)
        kept.append(c)
    cv2.drawContours(img, kept, -1, (0, 200, 0), 2)
    out = Path(path).with_name(Path(path).stem + "_measured.png")
    cv2.imwrite(str(out), img)
    if not dia:
        return {"n": 0, "rejected": rejected, "annotated": str(out)}
    d = np.array(dia)
    return {"n": len(d), "rejected": rejected, "mean_um": float(d.mean()), "sd_um": float(d.std(ddof=1)) if len(d) > 1 else 0.0,
            "cv_percent": float(100 * d.std(ddof=1) / d.mean()) if len(d) > 1 else 0.0,
            "min_um": float(d.min()), "max_um": float(d.max()), "annotated": str(out),
            "note": "CV under about 5% is usually called monodisperse; needs n of 30 or more to mean much"}


def width(path, um_per_px):
    """Width of the darkest band, measured on every row or column across it."""
    img, g = _gray(path)
    g = cv2.GaussianBlur(g, (5, 5), 0)
    _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(bw)
    if n < 2:
        return {"n": 0}
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    band = lab == k
    horizontal = stats[k, cv2.CC_STAT_WIDTH] >= stats[k, cv2.CC_STAT_HEIGHT]
    counts = band.sum(axis=0 if horizontal else 1)
    counts = counts[counts > 0]
    counts = counts[len(counts) // 10: len(counts) - len(counts) // 10]  # drop the ends
    img[band] = (0.5 * img[band] + np.array([0, 100, 0])).astype(np.uint8)
    out = Path(path).with_name(Path(path).stem + "_measured.png")
    cv2.imwrite(str(out), img)
    wu = counts * um_per_px
    return {"n_sections": int(len(wu)), "median_um": float(np.median(wu)), "sd_um": float(wu.std()),
            "direction": "horizontal band" if horizontal else "vertical band", "annotated": str(out),
            "note": "assumes the band runs along an image axis; tilt of 5 degrees reads about 0.4% wide"}


def selftest():
    d = Path(__file__).parent / "out" / "selftest"
    d.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    res = {}
    # ruler: 100 um pitch at 4.0 um/px = 25 px
    im = np.full((300, 900), 220, np.uint8)
    for x in np.arange(40, 880, 25.0):
        cv2.line(im, (int(round(x)), 60), (int(round(x)), 240), 40, 2)
    im = np.clip(im + rng.normal(0, 6, im.shape), 0, 255).astype(np.uint8)
    cv2.imwrite(str(d / "ruler.png"), im)
    s = scale(d / "ruler.png", 100)
    res["scale"] = {"true_um_per_px": 4.0, "measured": round(s["um_per_px"], 4)}
    # droplets: true mean 300 um, sd 9 um (CV 3%), at 4 um/px
    im = np.full((1200, 1600), 200, np.uint8)
    true = []
    for gy in range(6):
        for gx in range(8):
            dia = rng.normal(300, 9)
            true.append(dia)
            c = (int(120 + gx * 190 + rng.uniform(-15, 15)), int(120 + gy * 190 + rng.uniform(-15, 15)))
            cv2.circle(im, (c[0] * 16, c[1] * 16), int(round(dia / 4.0 / 2 * 16)), 70, -1, cv2.LINE_AA, 4)
    im = np.clip(cv2.GaussianBlur(im, (3, 3), 0) + rng.normal(0, 5, im.shape), 0, 255).astype(np.uint8)
    cv2.imwrite(str(d / "drops.png"), im)
    r = droplets(d / "drops.png", 4.0)
    true = np.array(true)
    res["droplets"] = {"true_mean_um": round(float(true.mean()), 1), "measured_mean_um": round(r["mean_um"], 1),
                       "true_cv": round(float(100 * true.std(ddof=1) / true.mean()), 2),
                       "measured_cv": round(r["cv_percent"], 2), "n": r["n"], "of": len(true)}
    # band: 500 um wide at 4 um/px = 125 px
    im = np.full((600, 900), 210, np.uint8)
    im[240:365, :] = 60
    im = np.clip(cv2.GaussianBlur(im, (5, 5), 0) + rng.normal(0, 5, im.shape), 0, 255).astype(np.uint8)
    cv2.imwrite(str(d / "band.png"), im)
    res["width"] = {"true_um": 500.0, "measured_um": round(width(d / "band.png", 4.0)["median_um"], 1)}
    return res


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("scale"); a.add_argument("image"); a.add_argument("--pitch-um", type=float, required=True)
    a = sub.add_parser("droplets"); a.add_argument("image"); a.add_argument("--um-per-px", type=float, required=True)
    a.add_argument("--min-um", type=float, default=20); a.add_argument("--max-um", type=float, default=5000)
    a = sub.add_parser("width"); a.add_argument("image"); a.add_argument("--um-per-px", type=float, required=True)
    sub.add_parser("selftest")
    args = ap.parse_args()
    if args.cmd == "scale":
        out = scale(args.image, args.pitch_um)
    elif args.cmd == "droplets":
        out = droplets(args.image, args.um_per_px, args.min_um, args.max_um)
    elif args.cmd == "width":
        out = width(args.image, args.um_per_px)
    else:
        out = selftest()
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
