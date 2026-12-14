"""Hold a pump flow that can be changed while running. Reads the wanted flow (ul/min, or 'stop') from a
control file once a second and logs time, flow and volume left.

    uv run --with pyserial python pump/run_ctl.py <control_file> <log_csv> [channel]
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pump

ctl, log, ch = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0
p = pump.Pumps(channels={ch: pump.CHANNELS[ch]})
cur = None
with open(log, "a") as f:
    f.write("unix_time,flow_ul_min_commanded,ul_left,note\n")
    try:
        while True:
            want = ctl.read_text().strip() if ctl.exists() else "0"
            if want == "stop":
                break
            want = float(want)
            note = ""
            if want != cur:
                p.set_flow(ch, want)
                cur, note = want, "flow changed"
            if p.ch[ch]["rate"] == 0.0 and want != 0.0:
                note = "stopped by soft limit or fault: " + "; ".join(p.events[-1:])
            f.write(f"{time.time():.3f},{p.ch[ch]['rate']},{p.position(ch):.1f},{note}\n")
            f.flush()
            time.sleep(1.0)
    finally:
        p.stop(ch)
        f.write(f"{time.time():.3f},0,{p.position(ch):.1f},runner ended\n")
        p.close()
