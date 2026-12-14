"""pump: drive the servo lead-screw syringe drivers (pump/syringe_driver.py) from a computer.

Bench status 2026-12-13: run on one bare STS3215 (12 V type, 12 V supply), no pump load. Step mode
moved the real shaft within a few counts at 300 and 20 ul/min; at 5 ul/min it fell about 10 % short.
Not yet run with the rod, pusher and syringe attached. A 12 V servo does not move on the 5 V supply.

    uv run --with pyserial python pump/pump.py --dry-run flow 0 100 --seconds 3
    uv run --with pyserial python pump/pump.py scan
    uv run --with pyserial python pump/pump.py set-id 1 2          # one servo on the bus at a time
    uv run --with pyserial python pump/pump.py home 0 --ml 10      # tell it where the plunger is now
    uv run --with pyserial python pump/pump.py prime 0 200         # push 200 ul quickly (negative = draw in)
    uv run --with pyserial python pump/pump.py flow 0 100          # 100 ul/min until Ctrl-C
    uv run --with pyserial python pump/pump.py pos

In code:
    from pump import Pumps
    p = Pumps()                      # or Pumps(dry_run=True)
    p.set_flow(0, 120.0); p.set_flow(1, 30.0)
    p.position(0)                    # ul left in syringe 0
    p.stop(0); p.prime(1, 50); p.close()

Talks the Feetech STS/SMS serial-bus protocol directly over pyserial (the only dependency;
`uv run --with pyserial ...` or `uv add pyserial`). Register addresses are from LeRobot's control
table (github.com/huggingface/lerobot, tag v0.3.3, src/lerobot/motors/feetech/tables.py). The
vendor SDK (`pip install feetech-servo-sdk`, module scservo_sdk) does the same job; it is not used
so that --dry-run can show every byte.

How flow is made: the servo runs in its step mode (operating mode 3: Goal_Position is a relative
number of steps, 4096 per turn). Ten times a second the host sends however many whole steps the
commanded flow has accumulated. If step mode does not behave that way on your firmware, set
CONTROL = "velocity" below (mode 1, Goal_Velocity in steps/s, corrected from position feedback).
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import sys
import threading
import time
from pathlib import Path

# =====================================================================================================
# CALIBRATION: everything you might need to change is here
# =====================================================================================================
COUNTS_PER_REV = 4096            # STS3215 encoder (Waveshare wiki "360deg/4096")
SCREW_PITCH_MM = 0.8             # M5 coarse thread
BORE_MM = 14.7                   # from Cooper's calipers: 10 mL over 58.9 mm of plunger travel. Calibrate by weight.
UL_PER_COUNT = math.pi / 4 * BORE_MM ** 2 * SCREW_PITCH_MM / COUNTS_PER_REV     # 0.0332 ul, calculated

CHANNELS = {
    # direction: +1 or -1, whichever servo rotation pushes the plunger IN. Channel 0 observed on the bench 2026-12-13:
    # positive servo steps OPEN the syringe (draw in), so pushing out is -1. Channel 1 assumed the same build.
    0: {"name": "water", "servo_id": 1, "ul_per_count": UL_PER_COUNT, "direction": -1,
        "min_ul": 300.0, "max_ul": 10000.0},
    1: {"name": "oil", "servo_id": 2, "ul_per_count": UL_PER_COUNT, "direction": -1,
        "min_ul": 300.0, "max_ul": 10000.0},
}
CONTROL = "step"                 # "step" (mode 3) or "velocity" (mode 1)
BAUD = 1_000_000                 # factory default (Waveshare wiki)
TORQUE_LIMIT = 600               # 0..1000 = 0..100 % of stall. Kept low: the screw multiplies force. 12 V servo on the 12 V supply.
ACCELERATION = 0                 # 0 = no ramp between hops (the setting used in the 2026-12-13 bench accuracy test)
MAX_FLOW_UL_MIN = 400.0          # same cap as loop/rig.py Q_MAX
PRIME_UL_MIN = 2000.0            # speed used by prime()
HOP_SPEED_FACTOR = 1.25          # each 0.1 s hop is run at this multiple of the average rate; lower = smoother, 4 = stop-start
TICK_S = 0.1
FOLLOW_ERROR_COUNTS = 400        # commanded minus measured; beyond this the channel stops (stall or jam)
STATE_FILE = Path(__file__).parent / "pump_state.json"

# ---- Feetech STS registers (address, bytes) ----
R_ID, R_MIN_LIM, R_MAX_LIM, R_MODE = (5, 1), (9, 2), (11, 2), (33, 1)
R_TORQUE_EN, R_ACC, R_GOAL_POS, R_GOAL_VEL, R_TORQUE_LIM, R_LOCK = (40, 1), (41, 1), (42, 2), (46, 2), (48, 2), (55, 1)
R_POS, R_LOAD = (56, 2), (60, 2)
NAMES = {5: "ID", 9: "Min_Position_Limit", 11: "Max_Position_Limit", 33: "Operating_Mode", 40: "Torque_Enable",
         41: "Acceleration", 42: "Goal_Position", 46: "Goal_Velocity", 48: "Torque_Limit", 55: "Lock",
         56: "Present_Position", 60: "Present_Load"}
PING, READ, WRITE = 0x01, 0x02, 0x03


def sign_mag(v, bit=15):
    """Feetech encodes negatives as magnitude plus a sign bit."""
    v = int(v)
    return (abs(v) & ((1 << bit) - 1)) | ((1 << bit) if v < 0 else 0)


def from_sign_mag(raw, bit=15):
    return -(raw & ((1 << bit) - 1)) if raw & (1 << bit) else raw


class Bus:
    """Half-duplex Feetech bus on a serial port."""

    def __init__(self, port=None, baud=BAUD):
        import serial                                   # pyserial
        port = port or self.find_port()
        self.ser = serial.Serial(port, baud, timeout=0.05)
        self.lock = threading.Lock()

    @staticmethod
    def find_port():
        c = sorted(glob.glob("/dev/tty.usbmodem*") + glob.glob("/dev/tty.usbserial*") + glob.glob("/dev/tty.wchusbserial*")
                   + glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
        if not c:
            raise RuntimeError("no USB serial port found; pass --port")
        return c[0]

    @staticmethod
    def packet(sid, instr, params=()):
        body = [sid, len(params) + 2, instr, *params]
        return bytes([0xFF, 0xFF, *body, (~sum(body)) & 0xFF])

    def _xfer(self, sid, instr, params=(), n_reply=0):
        with self.lock:
            self.ser.reset_input_buffer()
            self.ser.write(self.packet(sid, instr, params))
            r = self.ser.read(6 + n_reply)
        if len(r) < 6 + n_reply or r[0:2] != b"\xff\xff" or r[2] != sid:
            raise IOError(f"servo {sid}: no or bad reply {r.hex()}")
        if (~sum(r[2:-1])) & 0xFF != r[-1]:
            raise IOError(f"servo {sid}: checksum error {r.hex()}")
        return r[4], r[5:-1]                            # error byte, data

    def ping(self, sid):
        try:
            self._xfer(sid, PING)
            return True
        except IOError:
            return False

    def write(self, sid, reg, value):
        addr, n = reg
        self._xfer(sid, WRITE, [addr, *int(value).to_bytes(n, "little")])

    def read(self, sid, reg):
        addr, n = reg
        return int.from_bytes(self._xfer(sid, READ, [addr, n], n)[1], "little")

    def close(self):
        self.ser.close()


class DryBus(Bus):
    """Prints every packet instead of sending it, and pretends the servo obeys instantly."""

    def __init__(self, port=None, baud=BAUD, quiet=False):
        self.reg, self.quiet, self.lock = {}, quiet, threading.Lock()
        self.t = {}

    def _r(self, sid):
        return self.reg.setdefault(sid, {5: sid, 33: 0, 9: 0, 11: 4095, 56: 2048, "abs": 2048.0})

    def ping(self, sid):
        return sid in (c["servo_id"] for c in CHANNELS.values())

    def _advance(self, sid):
        r = self._r(sid)
        now = time.monotonic()
        dt = now - self.t.get(sid, now)
        self.t[sid] = now
        if r.get(33) == 1:
            r["abs"] += from_sign_mag(r.get(46, 0)) * dt
        r[56] = int(round(r["abs"])) % 4096

    def write(self, sid, reg, value):
        addr, n = reg
        self._advance(sid)
        r = self._r(sid)
        r[addr] = int(value)
        if addr == 42 and r.get(33) == 3:
            r["abs"] += from_sign_mag(int(value))
        if not self.quiet:
            pk = self.packet(sid, WRITE, [addr, *int(value).to_bytes(n, "little")])
            shown = from_sign_mag(int(value)) if addr in (42, 46) else int(value)
            print(f"DRY  id={sid} WRITE {NAMES.get(addr, addr)} = {shown:<7} bytes {pk.hex(' ')}")

    def read(self, sid, reg):
        self._advance(sid)
        return self._r(sid).get(reg[0], 0)

    def close(self):
        pass


class Pumps:
    """set_flow / stop / prime / position for every channel in CHANNELS, with soft limits.

    Position is the volume left in the syringe (ul), counted from `home()`. It is kept in
    pump_state.json between runs; the screw does not back-drive, so it stays true unless the
    syringe is changed or the pusher is moved by hand (then run home again)."""

    def __init__(self, port=None, dry_run=False, quiet=False, channels=None):
        self.dry = dry_run
        self.bus = DryBus(quiet=quiet) if dry_run else Bus(port)
        self.ch = {k: dict(v) for k, v in (channels or CHANNELS).items()}
        saved = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
        self.events = []
        for k, c in list(self.ch.items()):
            if not self.bus.ping(c["servo_id"]):
                self.events.append(f"channel {k} ({c['name']}): servo id {c['servo_id']} did not answer; channel disabled")
                del self.ch[k]
                continue
            c.update(ul=saved.get(str(k)), rate=0.0, acc=0.0, cmd_counts=0.0, meas_counts=0.0, fault=None,
                     last_raw=None, last_vel=None)
            self._configure(c)
            c["last_raw"] = self._raw(c)
        self._run = True
        self._lock = threading.RLock()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    # ---- servo setup ----
    def _configure(self, c):
        b, sid = self.bus, c["servo_id"]
        mode = 3 if CONTROL == "step" else 1
        b.write(sid, R_TORQUE_EN, 0)
        if b.read(sid, R_MODE) != mode or b.read(sid, R_MIN_LIM) != 0 or b.read(sid, R_MAX_LIM) != 0:
            b.write(sid, R_LOCK, 0)                     # unlock EEPROM; only written when something differs
            b.write(sid, R_MIN_LIM, 0)
            b.write(sid, R_MAX_LIM, 0)                  # both limits 0 = multi-turn (Feetech mode notes)
            b.write(sid, R_MODE, mode)
            b.write(sid, R_LOCK, 1)
        b.write(sid, R_TORQUE_LIM, TORQUE_LIMIT)
        b.write(sid, R_ACC, ACCELERATION)
        b.write(sid, R_GOAL_VEL, 0)
        b.write(sid, R_TORQUE_EN, 1)

    def _raw(self, c):
        return from_sign_mag(self.bus.read(c["servo_id"], R_POS)) % COUNTS_PER_REV

    # ---- public API ----
    def home(self, channel, ml):
        """Declare that the syringe on this channel holds `ml` right now (read it off the barrel)."""
        with self._lock:
            self.ch[channel]["ul"] = float(ml) * 1000.0
            self._save()

    def set_flow(self, channel, ul_per_min):
        """Positive pushes liquid out; negative draws in. Runs until changed, stopped or a soft limit."""
        c = self.ch[channel]
        if c["ul"] is None:
            raise RuntimeError(f"channel {channel}: run home first so the soft limits know where the plunger is")
        if c["fault"]:
            raise RuntimeError(f"channel {channel}: {c['fault']} (clear_fault after fixing the cause)")
        with self._lock:
            c["rate"] = max(-PRIME_UL_MIN, min(PRIME_UL_MIN, float(ul_per_min)))

    def stop(self, channel=None):
        with self._lock:
            for k in ([channel] if channel is not None else list(self.ch)):
                self.ch[k]["rate"] = 0.0
                self.ch[k]["acc"] = 0.0
                if CONTROL == "velocity":
                    self._send_vel(self.ch[k], 0)

    def prime(self, channel, ul):
        """Blocking: move `ul` at PRIME_UL_MIN (positive out, negative in), then restore the previous flow."""
        c = self.ch[channel]
        before, start = c["rate"], c["ul"]
        self.set_flow(channel, math.copysign(PRIME_UL_MIN, ul))
        while abs(c["ul"] - start) < abs(ul) and c["rate"] != 0.0:
            time.sleep(TICK_S / 2)
        self.set_flow(channel, before) if not c["fault"] else None
        return start - c["ul"]                          # ul pushed out (negative = drawn in)

    def position(self, channel):
        """ul left in the syringe by commanded steps, or None before home()."""
        return self.ch[channel]["ul"]

    def status(self, channel):
        c = self.ch[channel]
        return {"name": c["name"], "ul_left": c["ul"], "flow_ul_min": c["rate"], "fault": c["fault"],
                "commanded_counts": round(c["cmd_counts"], 1), "measured_counts": c["meas_counts"],
                "ul_per_count": c["ul_per_count"]}

    def clear_fault(self, channel):
        c = self.ch[channel]
        c["fault"], c["cmd_counts"], c["meas_counts"] = None, 0.0, 0.0

    def close(self):
        self.stop()
        self._run = False
        self._thread.join(timeout=1)
        self._save()
        for c in self.ch.values():
            if CONTROL == "velocity":
                self._send_vel(c, 0)
        self.bus.close()

    # ---- internals ----
    def _save(self):
        if not self.dry:
            STATE_FILE.write_text(json.dumps({str(k): c["ul"] for k, c in self.ch.items()}))

    def _send_vel(self, c, v):
        v = int(round(v))
        if v != c["last_vel"]:
            self.bus.write(c["servo_id"], R_GOAL_VEL, sign_mag(v))
            c["last_vel"] = v

    def _loop(self):
        last, n = time.monotonic(), 0
        while self._run:
            time.sleep(max(0.0, TICK_S - (time.monotonic() - last)))
            now = time.monotonic()
            dt, last = now - last, now
            with self._lock:
                for k, c in self.ch.items():
                    try:
                        self._tick(c, dt)
                    except IOError as e:
                        c["fault"], c["rate"] = f"bus error: {e}", 0.0
                n += 1
                if n % 50 == 0:
                    self._save()

    def _tick(self, c, dt):
        # measured motion: unwrap the single-turn encoder reading
        raw = self._raw(c)
        d = (raw - c["last_raw"] + COUNTS_PER_REV // 2) % COUNTS_PER_REV - COUNTS_PER_REV // 2
        c["last_raw"] = raw
        c["meas_counts"] += d
        if c["rate"] == 0.0 or c["ul"] is None:
            return
        # soft limits, in ul left in the syringe
        want_ul = c["rate"] / 60.0 * dt                                 # ul to push out this tick
        if (c["rate"] > 0 and c["ul"] - want_ul < c["min_ul"]) or (c["rate"] < 0 and c["ul"] - want_ul > c["max_ul"]):
            c["rate"], c["acc"] = 0.0, 0.0
            self._send_vel(c, 0) if CONTROL == "velocity" else None
            self.events.append(f"{c['name']}: soft limit reached at {c['ul']:.0f} ul; stopped")
            return
        counts = want_ul / c["ul_per_count"] * c["direction"]           # signed servo counts this tick
        c["ul"] -= want_ul
        c["cmd_counts"] += counts
        # In step mode the servo's position register is not the real shaft position (bench test 2026-12-13),
        # so the stall check only runs in velocity mode.
        if CONTROL == "velocity" and abs(c["cmd_counts"] - c["meas_counts"]) > FOLLOW_ERROR_COUNTS:
            c["fault"], c["rate"] = "following error: servo is not keeping up (jam, stall, or wrong mode)", 0.0
            self._send_vel(c, 0) if CONTROL == "velocity" else None
            return
        if CONTROL == "step":
            c["acc"] += counts
            whole = int(c["acc"])                                       # truncates toward zero
            if whole:
                c["acc"] -= whole
                speed = int(min(3000, max(4, HOP_SPEED_FACTOR * abs(counts) / dt + 1)))   # steps/s the servo may use for this hop
                if speed != c["last_vel"]:
                    self.bus.write(c["servo_id"], R_GOAL_VEL, speed)
                    c["last_vel"] = speed
                self.bus.write(c["servo_id"], R_GOAL_POS, sign_mag(whole))
        else:
            err = c["cmd_counts"] - c["meas_counts"]
            self._send_vel(c, counts / dt + 2.0 * err)


# =====================================================================================================
# Adapter for the closed loop in chipbench/loop (does not modify loop/rig.py)
# =====================================================================================================
def make_rig(pumps, camera_index=0, mode="calibrate", water_channel=0, oil_channel=1, um_per_px=None):
    """Return an object with loop/rig.py's interface (set_pumps, wait, frame, frame_pair, observe,
    set_mode) whose pumps are these servo drivers. UNTESTED: needs the microscope and both channels.
    The camera half is borrowed from rig.SerialRig; its caveats (um_per_px, frame timing) still apply."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "loop"))
    import cv2
    import numpy as np
    import rig as looprig

    class ServoPumpRig(looprig.Rig):
        def __init__(self):
            self._time = time
            self.pumps = pumps
            self.cam = cv2.VideoCapture(camera_index)
            self.um_per_px = um_per_px or looprig.UM_PER_PX
            self.mode, self.cmd, self.t0 = mode, [0.0, 0.0], time.time()

        @property
        def t(self):
            return time.time() - self.t0

        def set_pumps(self, water_ul_min, oil_ul_min):
            self.cmd = [float(np.clip(water_ul_min, 0, looprig.Q_MAX)), float(np.clip(oil_ul_min, 0, looprig.Q_MAX))]
            self.pumps.set_flow(water_channel, self.cmd[0])
            self.pumps.set_flow(oil_channel, self.cmd[1])

        def wait(self, seconds):
            time.sleep(seconds)

        def set_mode(self, m):
            self.mode = m

        frame = looprig.SerialRig.frame
        frame_pair = looprig.SerialRig.frame_pair

    return ServoPumpRig()


# =====================================================================================================
def main(argv=None):
    ap = argparse.ArgumentParser(description="servo syringe pumps (untested on hardware)")
    ap.add_argument("--dry-run", action="store_true", help="print the bus commands instead of sending them")
    ap.add_argument("--port")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan", help="list servo ids 1..20 that answer")
    s = sub.add_parser("set-id", help="change a servo id (only that servo on the bus)")
    s.add_argument("old", type=int); s.add_argument("new", type=int)
    s = sub.add_parser("home", help="declare the volume now in the syringe")
    s.add_argument("channel", type=int); s.add_argument("--ml", type=float, required=True)
    s = sub.add_parser("prime", help="move a volume quickly: positive out, negative in")
    s.add_argument("channel", type=int); s.add_argument("ul", type=float)
    s = sub.add_parser("flow", help="hold a flow until Ctrl-C or --seconds")
    s.add_argument("channel", type=int); s.add_argument("ul_per_min", type=float); s.add_argument("--seconds", type=float)
    sub.add_parser("pos", help="show each channel")
    a = ap.parse_args(argv)

    if a.cmd in ("scan", "set-id"):
        bus = DryBus() if a.dry_run else Bus(a.port)
        if a.cmd == "scan":
            print("servo ids answering:", [i for i in range(1, 21) if bus.ping(i)])
        else:
            bus.write(a.old, R_TORQUE_EN, 0); bus.write(a.old, R_LOCK, 0)
            bus.write(a.old, R_ID, a.new); bus.write(a.new, R_LOCK, 1)
            print(f"id {a.old} -> {a.new}; answers on new id: {bus.ping(a.new)}")
        return 0

    p = Pumps(a.port, dry_run=a.dry_run)
    try:
        if a.dry_run:
            for c in p.ch.values():
                c["ul"] = c["ul"] if c["ul"] is not None else 5000.0     # pretend half full
        if a.cmd == "home":
            p.home(a.channel, a.ml)
        elif a.cmd == "prime":
            print(f"moved {p.prime(a.channel, a.ul):+.1f} ul (commanded)")
        elif a.cmd == "flow":
            p.set_flow(a.channel, a.ul_per_min)
            t0 = time.time()
            try:
                while (a.seconds is None or time.time() - t0 < a.seconds) and p.ch[a.channel]["rate"] != 0.0:
                    time.sleep(0.2)
            except KeyboardInterrupt:
                pass
            p.stop(a.channel)
        for k in p.ch:
            print(k, p.status(k))
        for e in p.events:
            print("EVENT:", e)
    finally:
        p.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
