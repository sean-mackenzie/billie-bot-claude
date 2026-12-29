"""device_simulator: serve one simulated device on a fresh Linux PTY (E2 test equipment).

    ros2 run billiebot_sim device_simulator --run-dir DIR (--scenario FILE | --device motor_nano|sensor_nano)

DIR must be an existing directory owned by the caller holding none of the files below (the E2
harness creates a fresh one per simulator). The simulator creates each file atomically, never
replaces one and deletes nothing but its own temporary names:

    endpoint.json   role, PTY path and device number, pid, scenario identity (written once, O_EXCL)
    events.jsonl    the scenario's event history, at exit
    summary.json    device summary, fault states, wall-clock mapping and pump lag, at exit
    frames.jsonl    Motor Nano with `trace_frames` only: every PID frame with its outputs, input and counts, at exit

It opens no device other than the PTY it creates and never searches for serial ports. SIGTERM or
SIGINT stops it; it also stops after --duration-s. SIGUSR1 advances the fault trigger `at_signal`. Data source: MOCK.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import stat
import sys
import threading
from pathlib import Path

from .events import write_jsonl
from .isolation import ENDPOINT_FILE, FORMAT
from .scenario import Scenario, ScenarioError, nominal
from .transport.pty import Pump, PtyEndpoint

OUTPUTS = (ENDPOINT_FILE, "events.jsonl", "summary.json", "frames.jsonl")


def _check_run_dir(d: Path) -> None:
    st = os.lstat(d)
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise SystemExit("run directory must be a real directory (not a link)")
    if st.st_uid != os.getuid():
        raise SystemExit("run directory must belong to the current user")
    present = [n for n in OUTPUTS if os.path.lexists(d / n)]
    if present:
        raise SystemExit(f"run directory already holds simulator outputs {present}; nothing is replaced")


def _write_new(path: Path, doc: dict) -> None:
    """Create path with doc, atomically (a reader never sees a partial file) and never replacing a file:
    written to a private temporary name, then hard-linked to its final name (fails if that exists)."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.link(tmp, path)
    finally:
        os.unlink(tmp)  # only the temporary name this process just created


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="device_simulator", description=__doc__.splitlines()[0])
    ap.add_argument("--run-dir", required=True, type=Path)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--scenario", type=Path, help="scenario YAML (billiebot_sim.scenario)")
    g.add_argument("--device", choices=("motor_nano", "sensor_nano"), help="fault-free scenario of this device")
    ap.add_argument("--duration-s", type=float, default=None)
    a = ap.parse_args(argv)
    _check_run_dir(a.run_dir)
    try:
        sc = Scenario.load(a.scenario) if a.scenario else nominal(a.device)
    except (OSError, ScenarioError) as exc:
        print(f"scenario invalid: {exc}", file=sys.stderr)
        return 2
    device = sc.build()
    endpoint = PtyEndpoint()
    pump = Pump(device, endpoint)
    record = {"format": FORMAT, "role": sc.device, "path": endpoint.path, "rdev": list(endpoint.rdev),
              "pid": os.getpid(), "nominal_baud": device.baud, "token": secrets.token_hex(8),
              "scenario": sc.identity(), "data_source": "MOCK"}
    _write_new(a.run_dir / ENDPOINT_FILE, record)
    print(json.dumps({"endpoint": endpoint.path, "role": sc.device}), flush=True)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: pump.stop.set())
    def count(*_) -> None:                                   # the device looks at it in its next millisecond (faults: at_signal)
        device.signals += 1
    signal.signal(signal.SIGUSR1, count)
    t = threading.Thread(target=pump.run, kwargs={"duration_s": a.duration_s}, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.1)
    endpoint.close()
    write_jsonl(device.log.events, a.run_dir / "events.jsonl")
    if (frames := getattr(getattr(device, "fw", None), "frame_trace", None)):
        with open(a.run_dir / "frames.jsonl", "x", encoding="utf-8") as fh:
            fh.writelines(json.dumps(f) + "\n" for f in frames)
    _write_new(a.run_dir / "summary.json", {**device.summary(), "scenario": sc.identity(),
                                            "wall_start_epoch_s": pump.wall_start, "max_pump_lag_us": pump.max_lag_us,
                                            "transport": "linux-pty", "data_source": "MOCK"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
