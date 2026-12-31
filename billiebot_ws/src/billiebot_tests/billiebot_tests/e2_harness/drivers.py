"""The installed Nano drivers under test, their synthetic configuration, and the ROS station that plays the
supervisor and the arbiter (INC3-P03; #71, #72, #43).

  * Inputs: resolver inputs written into the run directory by billiebot_base/test/synthetic.py and passed
    through the launch arguments. No driver option relaxes a check; none exists.
  * start_driver(): `ros2 launch billiebot_base <driver>.launch.py` on a validated simulator endpoint.
  * Station: real ROS publishers of IF-ROS-04 (10 Hz) and IF-ROS-03 (30 Hz) with the register's QoS, and
    subscribers, in an own context and thread. Every message sent and received is kept with its time.
  * wire(): the bytes the simulator decoded as commands, with their times on the same clock (time.time();
    the simulator records the wall time of its simulation time zero).

The oracle `unauthorized()` decides from the station's own transmission log, not from anything the driver
reports, whether each non-zero `m` on the wire was covered by a lease and a command.
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from billiebot_common.config import resolver
from billiebot_common.qos import NOMINAL_RATE_HZ, q_cmd

from .environment import NON_OPERATIONAL_INPUTS
from .processes import ManagedProcess, ProcessGroup, wait_for
from .simulators import Simulator

ROOT = Path(os.environ.get("BILLIEBOT_CONFIG_ROOT", "/repo"))
NONE, NAVIGATION, MANUAL = 0, 1, 2
ENVELOPES = {0: (0.0, 0.0, 0.0, 0.0, 0.0), 1: (0.20, 0.8, 0.25, 0.5, 1.5), 2: (0.10, 0.5, 0.25, 0.5, 1.5),
             3: (0.15, 0.6, 0.25, 0.5, 1.5), 4: (0.0, 0.0, 0.0, 0.0, 0.0)}


def _load_synthetic():
    path = ROOT / "billiebot_ws/src/billiebot_base/test/synthetic.py"
    spec = importlib.util.spec_from_file_location("billiebot_base_synthetic_inputs", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


synthetic = _load_synthetic()


# --------------------------------------------------------------------------------- configuration
def repository_inputs() -> dict[str, str]:
    """The real repository configuration, every operational input stated absent."""
    return {"config_root": str(ROOT), **NON_OPERATIONAL_INPUTS}


def qualified_inputs(directory: Path, *, motor=(1, 1), encoder=(1, 1), pqr: dict | None = None, firmware: dict | None = None,
                     omit: tuple[str, ...] = (), signs: bool = True, imu: bool = False, planned: bool = True, accept: dict | None = None,
                     override: Path | None = None, policy: dict | None = None, modes: bool = False) -> dict[str, str]:
    """Direction-qualified synthetic inputs (the positive control), or with one part changed or omitted. modes: with a record that states every
    prerequisite of both modes instead, under which no nonphysical process runs."""
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    root = synthetic.config_root(d / "root", planned=planned, policy=policy)
    acc = synthetic.accepted(d, motor, encoder, signs=signs, imu=imu or not signs, **({"extra": accept} if accept else {}))
    out = {**NON_OPERATIONAL_INPUTS, "config_root": str(root), "accepted": str(acc)}
    if override is not None:
        out["override"] = str(override)
    res, _ = resolver.run({**out, "output_dir": str(d / "first"), "host_role": "development"}, {})
    out["pqr"] = str((synthetic.mode_record if modes else synthetic.direction_record)(d, res.identity["motion_relevant_sha256"], acc, **(pqr or {})))
    out["firmware_identity"] = str(synthetic.firmware_record(d, **(firmware or {})))
    for name in omit:
        out[name] = "none"
    return out


# --------------------------------------------------------------------------------------- driver
@dataclass
class Driver:
    process: ManagedProcess
    identity_file: Path

    def identity(self, timeout_s: float = 30.0) -> dict[str, Any]:
        def ready():
            return self.identity_file.exists() and self.identity_file.stat().st_size > 0
        wait_for(ready, timeout_s, "the launch's resolved configuration")
        return json.loads(self.identity_file.read_text())

    def stop(self) -> int:
        return self.process.stop()


def start_driver(group: ProcessGroup, name: str, executable: str, port: str, endpoint_dir: Path | str, inputs: dict[str, str], *,
                 data_source: str = "MOCK", env: dict[str, str] | None = None) -> Driver:
    out = group.run_dir / f"{name}-config"
    args = {"output_dir": out, "data_source": data_source, "port": port, "endpoint_dir": endpoint_dir, **inputs}
    argv = ["ros2", "launch", "billiebot_base", f"{executable}.launch.py"] + [f"{k}:={v}" for k, v in args.items() if str(v)]
    return Driver(group.start(name, argv, env=env), out / "effective" / "identity.json")


class HostFaults:
    """Faults on the host side of an installed driver's port or executor: e2/host_faults/sitecustomize.py, which
    documents them. They reach the process through its environment only."""

    def __init__(self, run_dir: Path, name: str, watch_targets: bool = False, watch_wheels: bool = False, watch_role: bool = False):
        self.control = Path(run_dir) / f"{name}-host"
        self.control.mkdir()
        if watch_targets:
            (self.control / "watch_targets").touch()
        if watch_wheels:
            (self.control / "watch_wheels").touch()
        if watch_role:
            (self.control / "watch_role").touch()
        code = ROOT / "billiebot_ws/src/billiebot_tests/e2/host_faults"
        self.env = {"E2_HOST_FAULTS": str(self.control), "PYTHONPATH": f"{code}:{os.environ.get('PYTHONPATH', '')}"}

    def cut_next_target(self, k: int) -> None:
        self._order("short_write", {"bytes": k})

    def cut_next_zero(self, k: int) -> None:
        """The first zero after a fault shows on the wire (no reply, or counts back near zero): the driver's answer to it, not a zero of another cause."""
        self._order("zero_write", {"bytes": k})

    def stall(self) -> None:
        (self.control / "stall").touch()

    def lose_statuses(self, on: bool) -> None:
        """Every second BaseStatus the driver publishes does not leave the process."""
        f = self.control / "lose_statuses"
        f.touch() if on else f.unlink()

    def _order(self, name: str, what: dict[str, Any] | None) -> None:
        if what is None:
            (self.control / name).unlink()
        else:
            part = self.control / "order"
            part.write_text(json.dumps(what))
            part.rename(self.control / name)

    def contradict(self, case: str | None) -> None:
        """Every second BaseStatus contradicts itself; None: no longer."""
        self._order("contradict", None if case is None else {"case": case})

    def disk(self, delay_s: float = 0.0, fail: str = "", request: bool = False) -> None:
        """Slow or failing flushes from now on; without arguments the storage is in order again. request: only those of a record with a request for a shutdown."""
        self._order("disk", {"delay_s": delay_s, "fail": fail, "request": request} if delay_s or fail else None)

    def hold_power(self, policy: int, file: Path) -> None:
        """The battery monitor stops between the flush of this policy state to `file` and the first message that would tell of it."""
        self._order("hold_power", {"policy": policy, "file": str(file)})

    def role(self, healthy_at: float, failed_at: float) -> None:
        """The Sensor Nano driver publishes a status at the first time and finds a failed role at the second."""
        self._order("role", {"healthy_at": healthy_at, "failed_at": failed_at})

    def late_command(self, on: bool) -> None:
        self._order("late_command", {} if on else None)

    def release(self) -> float:
        (self.control / "stall").unlink()
        return time.time()

    def log(self) -> list[dict[str, Any]]:
        return sorted((json.loads(line) for p in self.control.glob("host-*.jsonl") for line in p.read_text().splitlines()),
                      key=lambda e: e["t"])


# ----------------------------------------------------------------------------------- ROS station
@dataclass
class Row:
    """One row of a lease and command matrix: what is published, and what it means for the oracle.
    authorizes: its commands are ones that may be executed; lease_effect: its leases `grant` authority, `revoke` it,
    or do neither (`none`: a repetition or a message of a retired epoch). Default: grant when it authorizes."""
    name: str
    authorizes: bool = True
    source: int = NAVIGATION
    envelope: int = 1
    v: float = 0.20
    w: float = 0.80
    lease: dict[str, Any] = field(default_factory=dict)      # fields replaced in the lease; callables get the station
    command: dict[str, Any] = field(default_factory=dict)
    send_lease: bool = True
    send_command: bool = True
    expect: tuple[int, int] | None = None                    # final wire target; None: no non-zero target
    lease_effect: str = ""


STANDBY = Row("standby", False, source=NONE, envelope=0, lease={"validity": 0.0}, send_command=False)


class Station:
    def __init__(self, domain: int):
        import rclpy
        from rclpy.context import Context
        from rclpy.executors import SingleThreadedExecutor
        from billiebot_interfaces.msg import MotionAuthorization, MotionCommand
        self._rclpy = rclpy
        self.context = Context()
        rclpy.init(context=self.context, domain_id=domain)
        self.node = rclpy.create_node(f"e2_station_{os.getpid()}_{domain}", context=self.context)
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)
        self.lease_pub = self.node.create_publisher(MotionAuthorization, "/safety/motion_authorization",
                                                    q_cmd(NOMINAL_RATE_HZ["/safety/motion_authorization"]))
        self.command_pub = self.node.create_publisher(MotionCommand, "/motion/cmd_authorized",
                                                      q_cmd(NOMINAL_RATE_HZ["/motion/cmd_authorized"]))
        self.sent: list[dict[str, Any]] = []
        self.received: dict[str, list[tuple[float, Any]]] = {}
        self.epoch, self.sequence = 1000 + os.getpid() % 1000, 0
        self.interruption = 1                        # authorization interval, as the supervisor counts them
        self.row: Row | None = None
        self.period = 1 / 30                         # of the commands; a lease goes with every third
        self._lock, self._stop, self._tick = threading.RLock(), threading.Event(), 0
        self._threads = [threading.Thread(target=self._publish_loop, daemon=True), threading.Thread(target=self._spin, daemon=True)]
        for t in self._threads:
            t.start()

    # -- subscriptions
    def _spin(self) -> None:
        while not self._stop.is_set():
            self.executor.spin_once(timeout_sec=0.05)

    def subscribe(self, msg_type, topic: str, qos) -> list[tuple[float, Any]]:
        got = self.received.setdefault(topic, [])
        self.node.create_subscription(msg_type, topic, lambda m: got.append((time.time(), m)), qos)
        return got

    # -- lease and command publication
    def _publish_loop(self) -> None:
        due = time.monotonic()
        while not self._stop.is_set():
            with self._lock:
                if self.row is not None:
                    self._emit(self.row, self._tick % 3 == 0)
                    self._tick += 1
            due += self.period
            wait = due - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            else:
                due = time.monotonic()

    def set(self, row: Row | None) -> float:
        """The row in force from now on; its lease is published at once. Returns the time."""
        with self._lock:
            self.row, self._tick = row, 0
            t = time.time()
            if row is not None:
                self._emit(row, True)
                self._tick = 1
            return t

    def hold(self, row: Row | None, seconds: float) -> tuple[float, float]:
        t = self.set(row)
        time.sleep(seconds)
        return t, time.time()

    def _emit(self, row: Row, lease_due: bool) -> None:
        now = self.node.get_clock().now()
        value = lambda v: v(self) if callable(v) else v                             # noqa: E731
        if row.send_lease and lease_due:
            self.sequence += 1
            f = {"epoch": self.epoch, "sequence": self.sequence, "source": row.source, "validity": 0.30, "envelope": row.envelope,
                 "interruption": self.interruption, "session_id": "e2-session" if row.source else "", "mission_id": "e2-mission" if row.source == NAVIGATION else ""}
            f.update({k: value(v) for k, v in row.lease.items()})
            self._send_lease(f, now, row)
        if row.send_command:
            f = {"v": row.v, "w": row.w, "source": row.source, "lease_present": True, "epoch": self.epoch, "sequence": self.sequence,
                 "envelope": row.envelope, "input_present": True, "input_age": 0.01, "stamp": now.nanoseconds}
            f.update({k: value(v) for k, v in row.command.items()})
            self._send_command(f, now, row)

    @staticmethod
    def _fill_envelope(m, spec) -> None:
        eid, limits = spec if isinstance(spec, tuple) else (spec, ENVELOPES[spec])
        m.envelope_id = eid
        (m.max_linear_velocity, m.max_angular_velocity, m.max_wheel_speed, m.max_linear_acceleration,
         m.max_angular_acceleration) = limits

    def _send_lease(self, f, now, row: Row) -> None:
        from billiebot_interfaces.msg import MotionAuthorization
        m = MotionAuthorization()
        m.header.stamp = now.to_msg()
        m.epoch, m.sequence, m.source.value, m.validity_duration = f["epoch"], f["sequence"], f["source"], f["validity"]
        self._fill_envelope(m.envelope, f["envelope"])
        m.session_id, m.mission_id, m.interruption = f["session_id"], f["mission_id"], f.get("interruption", self.interruption)
        self.lease_pub.publish(m)
        self._note("lease", row, f)

    def _send_command(self, f, now, row: Row) -> None:
        from rclpy.time import Time

        from billiebot_interfaces.msg import MotionCommand
        m = MotionCommand()
        m.header.stamp = Time(nanoseconds=f["stamp"]).to_msg()
        m.linear_velocity, m.angular_velocity, m.source.value = f["v"], f["w"], f["source"]
        m.lease_present, m.lease_epoch, m.lease_sequence = f["lease_present"], f["epoch"], f["sequence"]
        self._fill_envelope(m.envelope_applied, f["envelope"])
        m.input_present, m.input_age, m.input_stamp = f["input_present"], f["input_age"], now.to_msg()
        self.command_pub.publish(m)
        self._note("command", row, f)

    def _note(self, kind: str, row: Row, f: dict[str, Any]) -> None:
        clean = {k: (repr(v) if isinstance(v, float) and not math.isfinite(v) else v) for k, v in f.items()}
        effect = (row.lease_effect or ("grant" if row.authorizes else "revoke")) if kind == "lease" else ""
        self.sent.append({"t": time.time(), "kind": kind, "row": row.name, "authorizes": row.authorizes, "effect": effect, **clean})

    # -- waiting
    def wait(self, topic: str, predicate: Callable[[Any], bool], timeout_s: float, what: str) -> tuple[float, Any]:
        """First message on topic, already received or still to come, that satisfies predicate."""
        got, i = self.received[topic], 0
        end = time.monotonic() + timeout_s
        while True:
            while i < len(got):
                if predicate(got[i][1]):
                    return got[i]
                i += 1
            if time.monotonic() > end:
                raise AssertionError(f"{what}: not seen on {topic} within {timeout_s} s; last: {got[-1][1] if got else None}")
            time.sleep(0.01)

    def close(self) -> None:
        self._stop.set()
        for t in self._threads:
            t.join(2.0)
        self.executor.shutdown()
        self.node.destroy_node()
        self._rclpy.shutdown(context=self.context)


def diagnostics(output: str, offset_s: float) -> list[dict[str, Any]]:
    """The diagnostic records of a motor_nano_driver's log (OD-INC4C-02), each with its wall time `t`."""
    rows = [json.loads(line[line.index("{"):]) for line in output.splitlines() if '"diagnostic"' in line]
    return [{**r, "t": r["monotonic"] + offset_s} for r in rows]


# --------------------------------------------------------------------------------- serial traces
def wire(sim: Simulator) -> list[tuple[float, str, tuple[int, int] | None]]:
    """(time, command letter, (left, right) of `m`) of every line the stopped simulator executed."""
    t0 = sim.summary()["wall_start_epoch_s"]
    out = []
    for e in sim.events():
        if e["kind"] == "COMMAND":
            d = e["detail"]
            out.append((t0 + e["t_us"] * 1e-6, d["cmd"], (int(d["argv1"] or 0), int(d["argv2"] or 0)) if d["cmd"] == "m" else None))
    return out


def overlapping(sim: Simulator, deadline_s: float, tolerance_s: float = 0.005) -> list[tuple[float, float]]:
    """Requests that arrived before the reply to the previous request was sent and before its reply deadline had passed:
    (time, interval). Empty when the transactions of the stopped simulator were strictly sequential. Compared in the simulator's whole
    microseconds: a reply and the next request can share one of its steps of 1 ms, and as sums of seconds since 1970 they then differ by
    0.24 us in either direction."""
    out, previous, replied = [], None, None
    for t, e in events(sim, "COMMAND", "REPLY"):
        now = e["t_us"]
        if e["kind"] == "REPLY":
            replied = now + e["detail"]["delay_us"]
            continue
        if previous is not None and not (replied is not None and replied <= now) and (now - previous) * 1e-6 < deadline_s - tolerance_s:
            out.append((t, (now - previous) * 1e-6))
        previous, replied = now, None
    return out


def events(sim: Simulator, *kinds: str) -> list[tuple[float, dict[str, Any]]]:
    t0 = sim.summary()["wall_start_epoch_s"]
    return [(t0 + e["t_us"] * 1e-6, e) for e in sim.events() if e["kind"] in kinds]


def replies(sim: Simulator) -> list[tuple[float, float, str, str]]:
    """(executed, delivered, request, reply) of every reply the stopped simulator sent, in order. The simulator's own
    record of which request caused a reply; replies queue behind a late one."""
    out, free = [], 0.0
    for t, e in events(sim, "REPLY"):
        free = max(free, t + e["detail"]["delay_us"] * 1e-6)
        out.append((t, free, e["detail"]["request"], e["detail"]["text"].strip()))
    return out


def restarts(sim: Simulator) -> list[dict[str, Any]]:
    """Every start on the wire (OD-INC4B-01): a non-zero `m` whose predecessor is none, a zero, or older than the auto-stop. With each
    the request directly before it: `zero` is its time when that is an `m 0 0`, `ok` the time its `OK` was delivered."""
    out, last_m, last, ok, free = [], None, None, None, 0.0
    for t, e in events(sim, "COMMAND", "REPLY"):
        d = e["detail"]
        if e["kind"] == "REPLY":
            free = max(free, t + d["delay_us"] * 1e-6)
            ok = free if d["request"] == "m 0 0" and d["text"].strip() == "OK" else None
            continue
        if d["cmd"] == "m":
            x = (int(d["argv1"] or 0), int(d["argv2"] or 0))
            if x != (0, 0) and (last_m is None or last_m[1] == (0, 0) or t - last_m[0] > 0.5):
                direct = last is not None and last[1:] == ("m", (0, 0))
                out.append({"t": t, "target": x, "zero": last[0] if direct else None, "ok": ok if direct else None})
            last_m = t, x
        last, ok = (t, d["cmd"], x if d["cmd"] == "m" else None), None
    return out


def check_restarts(sim: Simulator, tolerance_s: float = 0.010) -> list[dict[str, Any]]:
    """Each start has its own acknowledged zero directly before it, at most one PID frame old. tolerance_s: from the driver's last
    look at its clock to the simulator's, over a PTY."""
    rows = restarts(sim)
    bad = [r for r in rows if r["ok"] is None or not r["zero"] <= r["ok"] <= r["t"] + 0.001 or r["t"] - r["zero"] > 0.033 + tolerance_s]
    assert not bad, f"starts without a fresh acknowledged zero: {bad[:3]} of {len(bad)}/{len(rows)}"
    return rows


PTY_DEFAULT_BAUD = 38400


def wrong_baud(sim: Simulator, baud: int, setup_s: float = 0.1) -> list:
    """Evidence that the client used another line speed than `baud`. A PTY starts at the kernel's default, which the
    simulator may observe between the driver's open and its line setup, before any byte is sent: not counted."""
    opened = [t for t, _ in events(sim, "CONNECT")]
    seen = [(t, e["detail"]["client_baud"]) for t, e in events(sim, "CONNECT", "BAUD_MISMATCH")]
    return [(t, b) for t, b in seen if b != baud
            and not (b == PTY_DEFAULT_BAUD and any(0.0 <= t - o <= setup_s for o in opened))]


def unauthorized(trace, sent, tolerance_s: float, freshness_s: float = 0.25, validity_s: float = 0.30) -> tuple[list, float]:
    """Non-zero `m` lines not covered by an authorizing lease and an authorizing command published before
    them (the command also after the last hold or revocation), and the largest time by which a covered line exceeded its cover (latency of ROS and of the
    simulator's 1 ms steps; at most tolerance_s)."""
    leases = [s for s in sent if s["kind"] == "lease"]
    commands = [s for s in sent if s["kind"] == "command" and s["authorizes"]]
    bad, worst = [], 0.0
    for t, cmd, target in trace:
        if cmd != "m" or target == (0, 0):
            continue
        before = [s for s in leases if s["t"] <= t]
        granted = [s for s in before if s["effect"] == "grant"]
        cover = -math.inf
        if granted:
            last = granted[-1]
            limit = last["validity"] if isinstance(last["validity"], float) else 0.0
            end = last["t"] + min(validity_s, limit)
            revoked = [s["t"] for s in before if s["t"] > last["t"] and s["effect"] == "revoke"]
            cover = min([end] + revoked[:1])
        ended = max((s["t"] for s in before if s["effect"] == "revoke"), default=-math.inf)
        fresh = [s["t"] for s in commands if ended < s["t"] <= t]
        cover = min(cover, fresh[-1] + freshness_s if fresh else ended)
        excess = t - cover
        if excess > tolerance_s:
            bad.append((round(t, 4), target, round(excess, 4)))
        else:
            worst = max(worst, excess)
    return bad, worst
