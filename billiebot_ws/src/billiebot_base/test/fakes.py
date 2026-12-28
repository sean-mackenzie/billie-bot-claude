"""Test doubles of the billiebot_base E1 tests: a controlled clock and a scripted Motor Nano peer.

FakeMotorPort is written from the RevB contract (SW §12.3), independently of the driver's protocol module
and of billiebot_sim: it parses the request bytes itself and records every line with its time. Time only
moves when the driver waits (read with a time-out) or when a test advances the clock, so a cycle's
timing is exact and repeatable. It is not a motor model: encoder counts follow the target ideally.

Replies leave in the order of their requests, as from RevB (one loop, one transmit buffer): a delayed one holds back
those behind it. `answers` is the device's own record of which request sent each delivered reply. It labels
nothing on the wire; the driver has no access to it.
"""

from __future__ import annotations

import re

from billiebot_base import motor_driver_core as core
from billiebot_base.authorization import (ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, SOURCE_NAVIGATION,
                                          SOURCE_NONE, AuthorizationGate, Command, Envelope, Lease)
from billiebot_base.driver_config import MotorConfiguration, SnapshotIdentity
from billiebot_base.serial_port import PortLost

R, B, N, TF = 0.034, 0.310, 2000.0, 0.033
ACCEL = (0.5, 1.5)
WHEEL = 0.25
NORMAL = Envelope(ENV_NORMAL, 0.20, 0.8, WHEEL, *ACCEL)
NEAR_DOG = Envelope(ENV_NEAR_DOG, 0.10, 0.5, WHEEL, *ACCEL)
MANUAL = Envelope(ENV_MANUAL, 0.15, 0.6, WHEEL, *ACCEL)
NONE = Envelope(0, 0.0, 0.0, 0.0, 0.0, 0.0)
ZERO = Envelope(4, 0.0, 0.0, 0.0, 0.0, 0.0)


class Clock:
    def __init__(self, t: float = 100.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def configuration(**changes) -> MotorConfiguration:
    base = dict(identity=SnapshotIdentity("c" * 64, "d" * 64, "e" * 64), r=R, b=B, n=N, tf=TF, auto_stop=0.5,
                min_effective=3.0, motor_signs=(1, 1), encoder_signs=(1, 1), freshness=0.25, lease_validity=0.30,
                envelopes={e.envelope_id: e for e in (NORMAL, NEAR_DOG, MANUAL)}, wheel_max=WHEEL, layers={}, motion_blocks=())
    base.update(changes)
    return MotorConfiguration(**base)


def revb_parse(line: bytes) -> tuple[bytes, int, int]:
    """(command letter, arg1, arg2) that RevB executes for the characters since the last CR: `loop()` and
    `runCommand()` of ROSArduinoBridge.ino, character by character. Before the first space each character
    replaces the command; afterwards characters are appended to the current argument; atoi reads the leading integer."""
    cmd, argv, arg = b"", [b"", b"", b""], 0
    for c in (line[i:i + 1] for i in range(len(line))):
        if c == b" ":
            arg = min(arg + 1, 2)
        elif arg == 0:
            cmd = c
        else:
            argv[arg] += c
    assert max(map(len, argv)) < 16, "argument buffer overflow in the firmware"
    values = [int(m.group()) if (m := re.match(rb"[+-]?[0-9]+", a)) else 0 for a in argv]
    return cmd, values[1], values[2]


class FakeMotorPort:
    """latency: request-to-reply time. `rules` maps the 1-based number of a request (counted over all lines)
    or a predicate to one of: "drop", "reset" (the controller resets when it has executed the line; the reply is lost), ("delay", s), ("reply", bytes), ("extra", bytes), ("raise", None), and for the
    write itself: ("short", n) the host accepts n bytes; ("lose", n) it reports all, the device receives n;
    ("vanish", n) n bytes leave and the write fails. `lines` holds the raw characters of each executed line,
    `executed` what RevB makes of them."""

    def __init__(self, clock: Clock, latency: float = 0.003, signs=(1, 1)):
        self.clock, self.latency, self.signs = clock, latency, signs
        self.lines: list[tuple[float, bytes]] = []
        self.executed: list[tuple[float, bytes, int, int]] = []
        self.written: list[tuple[float, bytes]] = []      # every accepted write, terminated or not
        self.rules: list[tuple[object, object]] = []
        self.pending: list[tuple[float, bytes, int]] = []            # (due, reply, index of the request in `lines`)
        self.answers: list[tuple[float, bytes, int]] = []             # the same, as delivered to the host
        self.counts = [0.0, 0.0]
        self.target = (0, 0)
        self.t_motion = clock.t
        self.t_last_m = clock.t
        self.moving = True                     # the counts follow the target
        self.closed = False
        self.unsolicited = b""
        self._rx = b""

    # -- device model
    def _integrate(self, now: float) -> None:
        end = min(now, self.t_last_m + 0.5)     # auto-stop 0.5 s after the last m
        dt = max(0.0, end - self.t_motion)
        if self.moving:
            for i in (0, 1):
                self.counts[i] += self.signs[i] * self.target[i] * dt / 0.033
        self.t_motion = now

    def restart(self) -> None:
        """The controller resets: counts, target, line buffer and unsent replies are gone. It takes no time."""
        self._integrate(self.clock.t)
        self.counts, self.target, self._rx, self.pending = [0.0, 0.0], (0, 0), b"", []

    def _answer(self, line: bytes) -> bytes:
        now = self.clock.t
        self._integrate(now)
        cmd, *args = revb_parse(line)
        self.executed.append((now, cmd, *args))
        if cmd == b"b":
            return b"57600\r\n"
        if cmd == b"e":
            return b"%d %d\r\n" % (int(self.counts[0]), int(self.counts[1]))
        if cmd == b"r":
            self.counts = [0.0, 0.0]
            return b"OK\r\n"
        if cmd == b"m":
            self.target, self.t_last_m = (args[0], args[1]), now
            return b"OK\r\n"
        return b"Invalid Command\r\n"

    # -- port interface
    def write(self, data: bytes, timeout: float) -> int:
        assert not self.closed
        sent, received, gone = len(data), len(data), False
        for rule in list(self.rules):
            if rule[1][0] in ("short", "lose", "vanish") and self._matches(rule[0], (self._rx + data).strip(b"\r")):
                self.rules.remove(rule)
                received = min(rule[1][1], len(data))
                sent = len(data) if rule[1][0] == "lose" else received
                gone = rule[1][0] == "vanish"
                self.clock.t += 0.0 if rule[1][0] == "lose" else timeout
                break
        if sent:
            self.written.append((self.clock.t, data[:sent]))
        self._rx += data[:received]
        while b"\r" in self._rx:
            line, self._rx = self._rx.split(b"\r", 1)
            if line:
                self._line(line)
        if gone:
            raise PortLost("write failed: EIO")
        return sent

    def _matches(self, when, line: bytes) -> bool:
        return when(line) if callable(when) else when == len(self.lines)

    def _line(self, line: bytes) -> None:
        self.lines.append((self.clock.t, line))
        reply, at = self._answer(line), self.clock.t + self.latency
        for when, action in self.rules:
            if self._matches(when, line):
                if action == "drop":
                    return
                if action == "reset":
                    self.restart()
                    return
                if action[0] == "delay":
                    at += action[1]
                elif action[0] == "reply":
                    reply = action[1]
                elif action[0] == "extra":
                    reply += action[1]
                elif action[0] == "raise":
                    raise PortLost("write failed: EIO")
        at = max([at] + [p[0] for p in self.pending])
        self.pending.append((at, reply, len(self.lines) - 1))

    def read(self, timeout: float) -> bytes:
        assert not self.closed
        if self.unsolicited:
            data, self.unsolicited = self.unsolicited, b""
            return data
        end = self.clock.t + max(0.0, timeout)
        due = min((p[0] for p in self.pending), default=None)
        if due is None or due > end:
            self.clock.t = end
            return b""
        self.clock.t = max(self.clock.t, due)
        ready = [p for p in self.pending if p[0] <= self.clock.t]
        self.pending = [p for p in self.pending if p[0] > self.clock.t]
        self.answers += [(self.clock.t, p[1], p[2]) for p in ready]
        return b"".join(p[1] for p in ready)

    def close(self) -> None:
        self.closed = True

    # -- trace helpers
    def sent(self, prefix: bytes = b"") -> list[bytes]:
        return [line for _, line in self.lines if line.startswith(prefix)]


class Supervisor:
    """Plays the lease and command publishers against a gate."""

    def __init__(self, gate: AuthorizationGate, clock: Clock, epoch: int = 7):
        self.gate, self.clock, self.epoch, self.seq, self.stamp = gate, clock, epoch, 0, 1

    def lease(self, source=SOURCE_NAVIGATION, validity=0.30, envelope=NORMAL, **kw) -> Lease:
        self.seq += 1
        fields = dict(epoch=self.epoch, sequence=self.seq, source=source, validity=validity, envelope=envelope,
                      session_id="s1", mission_id="m1" if source == SOURCE_NAVIGATION else "")
        fields.update(kw)
        lease = Lease(**fields)
        self.gate.on_lease(lease, self.clock.t)
        return lease

    def standby(self) -> Lease:
        return self.lease(source=SOURCE_NONE, validity=0.0, envelope=NONE, session_id="", mission_id="")

    def command(self, v=0.1, w=0.0, source=SOURCE_NAVIGATION, envelope=NORMAL, **kw) -> Command:
        self.stamp += 1
        fields = dict(v=v, w=w, source=source, lease_present=True, epoch=self.epoch, sequence=self.seq,
                      envelope=envelope, input_present=True, input_age=0.01, stamp_ns=self.stamp)
        fields.update(kw)
        c = Command(**fields)
        self.gate.on_command(c, self.clock.t)
        return c


class Rig:
    """A MotorDriver on a fake port, with a supervisor that can keep it authorized cycle by cycle."""

    def __init__(self, config: MotorConfiguration | None = None, wall=lambda: 0.0, **port):
        self.clock = Clock()
        self.cfg = config or configuration()
        self.port = FakeMotorPort(self.clock, **port)
        self.gate = AuthorizationGate(self.cfg.freshness, self.cfg.lease_validity, self.cfg.motion_blocks)
        self.sup = Supervisor(self.gate, self.clock)
        self.opened = 0
        self.driver = core.MotorDriver(self.cfg, self.gate, self._open, clock=self.clock, wall_clock=wall)

    def _open(self):
        self.opened += 1
        return self.port

    def cycle(self, period: float = 1 / 30) -> core.Report:
        start = self.clock.t
        report = self.driver.cycle()
        self.clock.t = max(self.clock.t, start + period)
        return report

    def until(self, state: int, limit: int = 300) -> core.Report:
        for _ in range(limit):
            report = self.cycle()
            if report.state == state:
                return report
        raise AssertionError(f"state {core.STATE_NAMES[state]} not reached: {report}")

    def ready(self) -> core.Report:
        """Verified, inhibited, zero acknowledged."""
        self.until(core.INHIBITED)
        for _ in range(3):
            report = self.cycle()
        return report

    def drive(self, v: float, w: float = 0.0, cycles: int = 1, **kw) -> core.Report:
        for _ in range(cycles):
            self.sup.lease(**{k: x for k, x in kw.items() if k in ("source", "envelope")})
            self.sup.command(v, w, **kw)
            report = self.cycle()
        return report

    def active(self, v: float = 0.1, w: float = 0.0, cycles: int = 12, **kw) -> core.Report:
        self.ready()
        self.sup.standby()
        return self.drive(v, w, cycles, **kw)
