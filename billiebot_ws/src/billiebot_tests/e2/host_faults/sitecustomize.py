"""Host-side faults for an installed driver process, imposed from outside it (INC3-F01, -F03, -F04; E2 only).

Python imports this file at start-up when a test puts its directory on PYTHONPATH and names a control directory in
E2_HOST_FAULTS; nothing in the workspace installs, imports or knows it. The driver's own files are unchanged.
The faults stand in for what the kernel or the scheduler can do and a PTY or the simulator cannot be made to do:

  short_write    JSON {"bytes": k}: the next complete non-zero `m` line written to a terminal is accepted only up to
                 k bytes; the rest of that line is refused with EAGAIN, as a full output queue does.
  stall          while the file exists the ROS executor starts no callback; every other thread runs on. The first callbacks
                 it starts afterwards are recorded in their order, by timer function or topic.
  lose_statuses  while the file exists every second BaseStatus is given to nobody, as when a reader's queue overflows.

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
    spin_once, ready, watched = owner.spin_once, Executor.wait_for_ready_callbacks, [0]

    def started(self, *args, **kwargs):
        found = ready(self, *args, **kwargs)
        if watched[0]:
            watched[0] -= 1
            entity = found[1]
            name = getattr(entity, "topic_name", None) or getattr(entity, "srv_name", None)
            note(started=name or getattr(getattr(entity, "callback", None), "__name__", type(entity).__name__))
        return found
    Executor.wait_for_ready_callbacks = started

    def stalled(self, timeout_sec=None):
        if (control / "stall").exists():
            t = time.time()
            while (control / "stall").exists():
                time.sleep(0.002)
            note(fault="stall", since=t)
            watched[0] = 40
        return spin_once(self, timeout_sec=timeout_sec)
    owner.spin_once = stalled

    from rclpy.publisher import Publisher
    publish, count = Publisher.publish, [0]

    def lossy(self, msg):
        if type(msg).__name__ == "BaseStatus" and (control / "lose_statuses").exists():
            count[0] += 1
            if count[0] % 2:
                note(fault="lose_statuses", sequence=msg.status_sequence, instance=msg.instance_id)
                return None
        return publish(self, msg)
    Publisher.publish = lossy


if os.environ.get("E2_HOST_FAULTS"):
    _install(Path(os.environ["E2_HOST_FAULTS"]))
