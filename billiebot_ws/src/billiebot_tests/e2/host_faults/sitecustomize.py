"""Host-side faults for an installed driver process, imposed from outside it (INC3-F01, -F03, -F04; E2 only).

Python imports this file at start-up when a test puts its directory on PYTHONPATH and names a control directory in
E2_HOST_FAULTS; nothing in the workspace installs, imports or knows it. The driver's own files are unchanged.
The faults stand in for what the kernel or the scheduler can do and a PTY or the simulator cannot be made to do:

  short_write    JSON {"bytes": k}: the next complete non-zero `m` line written to a terminal is accepted only up to
                 k bytes; the rest of that line is refused with EAGAIN, as a full output queue does.
  zero_write     JSON {"bytes": k}: the same for the first complete `m 0 0` line after a fault has shown on the wire since the order was given: a
                 request without a reply, or encoder counts that fell back to near zero. A zero of another cause before that is written as it
                 is; the driver has some of its own, as when it processes a command before the lease that the command names.
  stall          while the file exists the ROS executor starts no callback; every other thread runs on. The first callbacks
                 it starts afterwards are recorded in their order, by timer function or topic.
  lose_statuses  while the file exists every second BaseStatus is given to nobody, as when a reader's queue overflows.
  contradict     JSON {"case": name}: while it exists every second BaseStatus contradicts itself (`contradiction`).
  disk           JSON {"delay_s": s, "fail": "" | "file" | "directory"}: while it exists the flush of a file waits s seconds first, and
                 the flush of a file or of a directory fails, as on slow or failing storage. A rename before the failing flush of the
                 directory has happened: whether it will survive is what such an error leaves open.
                 With "request": true only a file of the supervisor that has a request for a shutdown in it is treated so; what it wrote before lands.
  hold_power     JSON {"policy": n, "file": path}: the first PowerStatus with this policy state or a later one is not given to anyone. The publishing thread waits in front of it until
                 the file and its directory have been flushed with that state in it, records what is on the disk and stays there: the instant between the record and the message,
                 where a test then ends the process.
  late_command   while the file exists the motor driver's serial thread, having computed a zero target, goes on only when the next
                 command that asks for motion has reached its gate (or after 0.1 s), as when the operating system suspends it
                 there. Needs the file `watch_targets` when the process starts; with that alone the thread is only observed.
                 Recorded for every cycle in which a command reached the gate between the first target and the driver's next look.
  watch_wheels   no fault: with this file at its start the supervisor's process records every wheel measurement it was given and how it dated it, for
                 the judgement of a confirmed standstill (e2_harness/standstill.py).
  role           JSON {"healthy_at": t, "failed_at": t} [system time]: the Sensor Nano driver publishes its own status at the first time, whatever it says
                 then, and finds at the second that the role verification failed, as with another device on the port. Needs the file `watch_role` when
                 the process starts.

Every terminal write and each fault applied is recorded in host-<pid>.jsonl with its wall time."""

import contextlib
import json
import os
import stat
import threading
import time
from pathlib import Path


def _install(control: Path) -> None:
    write, read = os.write, os.read
    refused = []
    line = {"answered": True, "shown": False, "armed": False, "text": b"", "counts": 0}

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
        if data[:1].isalpha() and data.endswith(b"\r"):
            armed = (control / "zero_write").exists()
            line["shown"] = armed and line["armed"] and (line["shown"] or not line["answered"])
            line["answered"], line["armed"] = False, armed
        order = control / ("zero_write" if data == b"m 0 0\r" else "short_write")
        if data.startswith(b"m ") and data.endswith(b"\r") and order.exists() and (order.name == "short_write" or line["shown"]):
            k = json.loads(order.read_text())["bytes"]
            order.unlink()
            sent = write(fd, data[:k]) if k else 0
            refused.append(data[sent:])
            note(write=data[:sent].decode("ascii"), of=data.decode("ascii"), fault=order.name)
            if not sent:
                raise BlockingIOError(11, "refused by the E2 host fault")
            return sent
        sent = write(fd, data)
        note(write=data[:sent].decode("ascii"))
        return sent

    def heard(fd, n):
        data = read(fd, n)
        if os.isatty(fd):
            *whole, line["text"] = (line["text"] + data).split(b"\n")
            for reply in whole:
                line["answered"] = True
                with contextlib.suppress(ValueError):                            # "<left> <right>", the reply to `e`
                    left, right = (abs(int(x)) for x in reply.split())
                    line["shown"] |= line["counts"] >= 200 and max(left, right) < 100
                    line["counts"] = max(left, right)
        return data
    os.write, os.read = limited, heard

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

    def hold_power(msg):
        try:
            order = json.loads((control / "hold_power").read_text())
        except (FileNotFoundError, ValueError):
            return
        if msg.policy_state < order["policy"]:
            return
        arrived = time.time()
        while not (flushed and flushed[0]["critical"] and (msg.policy_state < 4 or flushed[0]["shutdown"])):
            time.sleep(0.001)
        note(fault="hold_power", sequence=msg.status_sequence, instance=msg.instance_id, policy=msg.policy_state, arrived=arrived, monotonic=time.monotonic(), pid=os.getpid(),
             measured=msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9, flushed_at=flushed[1], file=flushed[0])
        while True:
            time.sleep(1.0)

    def lossy(self, msg):
        if type(msg).__name__ == "PowerStatus":
            hold_power(msg)
        if type(msg).__name__ == "BaseStatus" and (order := control / "contradict").exists():
            count[0] += 1
            if count[0] % 2:
                with contextlib.suppress(FileNotFoundError, ValueError):         # it has just been withdrawn
                    case = json.loads(order.read_text())["case"]
                    contradiction(msg, case)
                    note(fault="contradict", case=case, sequence=msg.status_sequence, instance=msg.instance_id)
        if type(msg).__name__ == "BaseStatus" and (control / "lose_statuses").exists():
            count[0] += 1
            if count[0] % 2:
                note(fault="lose_statuses", sequence=msg.status_sequence, instance=msg.instance_id)
                return None
        if type(msg).__name__ == "BaseStatus":
            contradiction.stamp = msg.header.stamp
        return publish(self, msg)
    Publisher.publish = lossy

    flush, flushed = os.fsync, []

    def disk(fd):
        with contextlib.suppress(FileNotFoundError, ValueError):
            order = json.loads((control / "disk").read_text())
            kind = "directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"
            if order.get("request") and (kind == "directory" or not json.loads(Path(f"/proc/self/fd/{fd}").read_text()).get("shutdown_reason")):
                return flush(fd)
            if kind == "file" and order.get("delay_s"):
                time.sleep(order["delay_s"])
            note(fault="disk", of=kind, delay_s=order.get("delay_s", 0.0) if kind == "file" else 0.0, failed=order.get("fail") == kind)
            if order.get("fail") == kind:
                raise OSError(5, "refused by the E2 host fault")
        done = flush(fd)
        with contextlib.suppress(FileNotFoundError, ValueError):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                order = json.loads((control / "hold_power").read_text())
                flushed[:] = [json.loads(Path(order["file"]).read_text()), time.time()]
        return done
    os.fsync = disk
    if (control / "watch_targets").exists():
        watch_targets(control, note)
    if (control / "watch_wheels").exists():
        watch_wheels(note)
    if (control / "watch_role").exists():
        watch_role(control, note)


def contradiction(m, case):
    """What no correct driver says (INC4B2-F03, INC4B3-F02). The message is otherwise the one it was about to publish."""
    if case == "not a number":                   # claims a measurement and has none
        m.measured_valid, m.measured_cpf = True, [float("nan"), 0.0]
    elif case == "motion under a repeated stamp":
        before = contradiction.stamp or m.header.stamp
        m.measured_valid, m.measured_cpf, m.header.stamp = True, [20.0, 20.0], before
    elif case == "invalid with a new stamp":     # has a new sample and does not say what it showed
        m.measured_valid, m.measured_cpf, m.measured_wheel_speed = False, [float("nan")] * 2, [float("nan")] * 2
    elif case == "older than its stamp":         # looks like a missed poll, but for an age its stamp cannot have (INC4B3-F02)
        before = contradiction.stamp or m.header.stamp
        m.measured_valid, m.measured_cpf, m.measured_wheel_speed, m.header.stamp = False, [float("nan")] * 2, [float("nan")] * 2, before
        m.measurement_age = time.time() - (before.sec + before.nanosec * 1e-9) + 0.080
    else:
        raise SystemExit(f"unknown contradiction {case!r}")


contradiction.stamp = None


def watch_targets(control, note):
    """INC4B2-F01. Between the driver's computation of a target and its next look at the gate."""
    from billiebot_base.authorization import AuthorizationGate
    from billiebot_base.motor_driver_core import MotorDriver
    plan, begin, evaluate, receive = MotorDriver._plan, MotorDriver._begin_cycle, AuthorizationGate.evaluate, AuthorizationGate.on_command
    state, arrived = {"first": None, "commands": 0}, threading.Event()

    def begun(self):
        state["first"] = None
        return begin(self)

    def planned(self, d):
        out = plan(self, d)
        if state["first"] is None:
            forced = False
            arrived.clear()
            state["first"], state["commands"], state["at"] = out[0].counts, state["received"], time.time()
            if out[0].counts == (0, 0) and (control / "late_command").exists():
                forced = arrived.wait(0.1)
            state["forced"] = forced
        return out

    def looked(self, now):
        first = state["first"]
        if first is not None and threading.current_thread().name == "motor_serial":
            state["first"] = ()
            if first != () and state["received"] != state["commands"]:
                note(update_after_target=list(first), v=state["v"], w=state["w"], forced=state["forced"], planned_at=state["at"])
        return evaluate(self, now)

    def received(self, command, now):
        receive(self, command, now)
        state["received"], state["v"], state["w"] = state["received"] + 1, command.v, command.w
        if command.v or command.w:
            arrived.set()
    state["received"] = 0
    MotorDriver._plan, MotorDriver._begin_cycle = planned, begun
    AuthorizationGate.evaluate, AuthorizationGate.on_command = looked, received


def watch_wheels(note):
    """INC5B2-V01. What `Wheels.offer` was given and the date it gave it, with the last passes of the loop that a waiting time is counted from."""
    from billiebot_safety.evidence import ReceiptClock, Wheels
    offer, tick, seen = Wheels.offer, ReceiptClock.tick, {"ticks": [], "gap": 0.0}

    def ticked(self, t):
        seen["ticks"], seen["gap"] = [*seen["ticks"][-2:], t], self.period + self.tolerance
        return tick(self, t)

    def offered(self, m, stamp_ns, moving, t, latency, held=0.0, usable=True):
        taken = offer(self, m, stamp_ns, moving, t, latency, held, usable)
        note(wheels={"t": t, "instance": m.instance_id, "sequence": m.status_sequence, "stamp": stamp_ns * 1e-9, "age": m.measurement_age, "latency": latency,
                     "held": held, "moving": moving, "taken": taken, "at": self._at if taken else None, "ticks": seen["ticks"], "gap": seen["gap"]})
        return taken
    Wheels.offer, ReceiptClock.tick = offered, ticked


def watch_role(control, note):
    """INC5-F05 within 0.2 s. The statuses are the driver's own, from its own executor; only their time and the failure are given."""
    from billiebot_base import sensor_stream as st
    from billiebot_base.sensor_nano_driver import SensorNanoDriver
    init, drain, due = SensorNanoDriver.__init__, SensorNanoDriver._drain, []

    def orders(self):
        while True:
            with contextlib.suppress(FileNotFoundError, ValueError):
                order = json.loads((control / "role").read_text())
                (control / "role").unlink()
                for what in ("healthy_at", "failed_at"):
                    time.sleep(max(0.0, order[what] - time.time()))
                    due.append(what)
                    self._ready.trigger()
            time.sleep(0.001)

    def started(self):
        init(self)
        threading.Thread(target=orders, args=(self,), daemon=True).start()

    def drained(self):
        while due:
            what, self._status_key = due.pop(0), None
            if what == "failed_at":
                s = self.stream
                s.state, s.role, s.role_reason = st.FAULT_ROLE, st.ROLE_FAILED, "the E2 host fault: another device"
                s.reason = f"{st.FLT_ROLE}: {s.role_reason}"
            note(fault="role", what=what)
        drain(self)
    SensorNanoDriver.__init__, SensorNanoDriver._drain = started, drained


if os.environ.get("E2_HOST_FAULTS"):
    _install(Path(os.environ["E2_HOST_FAULTS"]))
