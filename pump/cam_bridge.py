"""Camera bridge: run this from the macOS Terminal app (which can be given camera permission) so that
other processes can read the microscope picture from a file.

    cd "/path/to/chipbench"
    uv run python pump/cam_bridge.py            # lists cameras, then streams the last one found
    uv run python pump/cam_bridge.py 1          # stream a specific camera index

Writes pump/out/cam/latest.jpg about five times a second (and cam<N>_probe.jpg once per camera at start).
Stop with Ctrl-C.
"""
import os
import sys
import time
from pathlib import Path

import cv2

OUT = Path(__file__).parent / "out" / "cam"
OUT.mkdir(parents=True, exist_ok=True)

found = []
for i in range(4):
    cap = cv2.VideoCapture(i)
    ok, img = cap.read() if cap.isOpened() else (False, None)
    if ok:
        found.append(i)
        cv2.imwrite(str(OUT / f"cam{i}_probe.jpg"), img)
        print(f"camera {i}: {img.shape[1]} x {img.shape[0]}")
    cap.release()
if not found:
    sys.exit("No camera could be opened. If macOS asked for camera permission, allow it and run this again.")

idx = int(sys.argv[1]) if len(sys.argv) > 1 else found[-1]
print(f"streaming camera {idx} to {OUT / 'latest.jpg'}  (Ctrl-C to stop)")
cap = cv2.VideoCapture(idx)
# ask for the largest picture the camera will really deliver, and log what each request returns
best, modes = None, []
for w, h in ((3840, 2160), (2592, 1944), (1920, 1080), (1600, 1200), (1280, 960), (1280, 720), (640, 480)):
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
    for _ in range(3):
        ok, img = cap.read()
    if ok:
        got = (img.shape[1], img.shape[0])
        modes.append(f"asked {w}x{h} -> got {got[0]}x{got[1]}")
        if best is None or got[0] * got[1] > best[0] * best[1]:
            best = got
(OUT / "modes.txt").write_text("\n".join(modes) + f"\nusing {best}\n")
print("\n".join(modes))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, best[0])
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, best[1])
# Flat-field correction: if out/cam/flat.npy exists (an averaged picture of the bare backlight), every frame is
# divided by it, which evens out brightness and colour across the field. Delete flat.npy to turn it off.
import numpy as np
_flat = {"m": 0.0, "gain": None}


def flatten(img):
    f = OUT / "flat.npy"
    if not f.exists():
        return img
    m = f.stat().st_mtime
    if m != _flat["m"]:
        flat = np.load(f).astype(np.float32)
        if flat.shape != img.shape:
            return img
        target = float(np.percentile(flat.mean(axis=2), 90))          # level of the bright part of the bare field
        _flat["gain"], _flat["m"] = np.clip(target / np.maximum(flat, 1.0), 0.2, 6.0), m
    return np.clip(img.astype(np.float32) * _flat["gain"] * 0.92, 0, 255).astype(np.uint8)


# Recording: while the file out/cam/RECORD exists (its text is the run name), every raw frame is saved to
# out/cam/rec/<run>/f_000001.jpg with a line in frames.csv (frame number, unix time). Delete RECORD to stop.
n, last_view, rec_n, rec_dir, csv = 0, 0.0, 0, None, None
while True:
    ok, img = cap.read()
    if not ok:
        time.sleep(0.05)
        continue
    now = time.time()
    flag = OUT / "RECORD"
    if flag.exists():
        if rec_dir is None:
            rec_dir = OUT / "rec" / (flag.read_text().strip() or time.strftime("run_%H%M%S"))
            rec_dir.mkdir(parents=True, exist_ok=True)
            rec_n = len(list(rec_dir.glob("f_*.jpg")))
            csv = open(rec_dir / "frames.csv", "a")
        rec_n += 1
        cv2.imwrite(str(rec_dir / f"f_{rec_n:06d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        csv.write(f"{rec_n},{now:.3f}\n")
        csv.flush()
    elif rec_dir is not None:
        csv.close()
        rec_dir, csv = None, None
    if now - last_view >= 0.2:
        last_view = now
        cv2.imwrite(str(OUT / "raw_tmp.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        os.replace(OUT / "raw_tmp.jpg", OUT / "latest_raw.jpg")
        tmp = OUT / "latest_tmp.jpg"
        cv2.imwrite(str(tmp), flatten(img), [cv2.IMWRITE_JPEG_QUALITY, 95])
        os.replace(tmp, OUT / "latest.jpg")
        n += 1
        if n % 25 == 0:
            print(f"{n} view frames, recording: {rec_dir.name + ' ' + str(rec_n) if rec_dir else 'off'}   ", end="\r", flush=True)
