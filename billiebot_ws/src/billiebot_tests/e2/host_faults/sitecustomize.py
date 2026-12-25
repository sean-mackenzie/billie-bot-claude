"""Host-side faults for an installed driver process, imposed from outside it (INC3-F01, -F03, -F04; E2 only).

Python imports this file at start-up when a test puts its directory on PYTHONPATH and names a control directory in
E2_HOST_FAULTS; nothing in the workspace installs, imports or knows it. The driver's own files are unchanged.
Both faults stand in for what the kernel or the scheduler can do and a PTY or the simulator cannot be made to do:

  short_write    JSON {"bytes": k}: the next complete non-zero `m` line written to a terminal is accepted only up to
                 k bytes; the rest of that line is refused with EAGAIN, as a full output queue does.
  stall          while the file exists the ROS executor starts no callback; every other thread runs on.

Every terminal write and each fault applied is recorded in host-<pid>.jsonl with its wall time."""

import json
import os
import time
from pathlib import Path


def _install(control: Path) -> None:
    write = os.write
    refused = []

    def note(**what):
        with open(control / f"host-{os.getpid()}.jsonl", "a", encoding="ascii") as f:
            f.write(json.dumps({"t": time.time(), **what}) + "\n")

    def limited(fd, data):
        if not os.isatty(fd):
            return write(fd, data)
        data = bytes(data)
        if refused and data == refused[0]:
            raise BlockingIOError(11, "refused by the E2 host fault")
        refused.clear()
        order = control / "short_write"
        if data.startswith(b"m ") and data.endswith(b"\r") and data != b"m 0 0\r" and order.exists():
            k = json.loads(order.read_text())["bytes"]
            order.unlink()
            sent = write(fd, data[:k]) if k else 0
            refused.append(data[sent:])
            note(write=data[:sent].decode("ascii"), of=data.decode("ascii"), fault="short_write")
            if not sent:
                raise BlockingIOError(11, "refused by the E2 host fault")
            return sent
        sent = write(fd, data)
        note(write=data[:sent].decode("ascii"))
        return sent
    os.write = limited

    from rclpy.executors import Executor, SingleThreadedExecutor
    owner = SingleThreadedExecutor if "spin_once" in vars(SingleThreadedExecutor) else Executor
    spin_once = owner.spin_once

    def stalled(self, timeout_sec=None):
        if (control / "stall").exists():
            t = time.time()
            while (control / "stall").exists():
                time.sleep(0.002)
            note(fault="stall", since=t)
        return spin_once(self, timeout_sec=timeout_sec)
    owner.spin_once = stalled


if os.environ.get("E2_HOST_FAULTS"):
    _install(Path(os.environ["E2_HOST_FAULTS"]))
