"""Reproducible fault selection, scheduling, activation and clearing (SW §31.4).

A fault is selected by name, scheduled by one explicit trigger and cleared by at most one explicit
condition. Triggers and clears use simulation quantities (at_signal excepted), never wall-clock time, so
that a schedule replays identically:

  trigger   at_us        simulation time since the device was created [us]
            at_signal    the n-th SIGUSR1 the simulator process received (1-based). The one trigger that is not a simulation
                         quantity: for E2 tests in which the fault has to follow an event of the ROS graph. The simulation time of
                         the activation is in the event log; such a schedule does not replay identically
            at_command   the n-th complete host command received (Motor Nano, 1-based)
            at_frame     the n-th PID frame executed (Motor Nano, 1-based)
            at_moving_frame  the n-th PID frame executed under a target (Motor Nano, 1-based)
            at_record    the n-th record formed by the firmware (Sensor Nano, 1-based)
            after_reset_us  this long after the latest reset by a `reset` fault; never without one (Motor Nano) [us]
            after_no_reply_us  this long after the latest reply that a `no_reply` fault kept back; never without one (Motor Nano) [us]
  clear     count        after the fault has been applied this many times
            duration_us  this long after activation
            (none)       stays active

Each device declares which triggers it counts and which clears each of its faults supports
(`triggers`, `clears`). Anything else is refused when the schedule is built, never accepted and then
silently ignored: a state fault that the device only queries (never applies) cannot clear by
`count`, and a persistent fault (a substituted device) supports no clear at all.

Activation and clearing are recorded in the device's event log with the fault's parameters; a fault
is cleared once.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .events import EventLog

TRIGGERS = ("at_us", "at_signal", "at_command", "at_frame", "at_moving_frame", "at_record", "after_reset_us", "after_no_reply_us")
CLEARS = ("count", "duration_us")
PENDING, ACTIVE, CLEARED = "PENDING", "ACTIVE", "CLEARED"


class FaultError(ValueError):
    pass


@dataclass
class FaultSpec:
    fault: str
    trigger: dict[str, int]
    clear: dict[str, int] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    state: str = PENDING
    activated_us: int | None = None
    applied: int = 0

    @classmethod
    def from_dict(cls, d: dict[str, Any], allowed: dict[str, set[str]], triggers: tuple[str, ...] = TRIGGERS,
                  clears: dict[str, tuple[str, ...]] | None = None) -> "FaultSpec":
        if not isinstance(d, dict):
            raise FaultError(f"fault entry must be a mapping, got {type(d).__name__}")
        unknown = set(d) - {"fault", "trigger", "clear", "params"}
        if unknown:
            raise FaultError(f"fault entry: unknown keys {sorted(unknown)}")
        name = d.get("fault")
        if name not in allowed:
            raise FaultError(f"unknown fault {name!r}; this device supports {sorted(allowed)}")
        trig = d.get("trigger")
        if not isinstance(trig, dict) or len(trig) != 1 or next(iter(trig)) not in TRIGGERS:
            raise FaultError(f"fault {name}: trigger must be exactly one of {TRIGGERS}")
        if next(iter(trig)) not in triggers:
            raise FaultError(f"fault {name}: trigger {next(iter(trig))} is not counted by this device; "
                             f"supported: {triggers}")
        clear = d.get("clear") or {}
        if not isinstance(clear, dict) or len(clear) > 1 or (clear and next(iter(clear)) not in CLEARS):
            raise FaultError(f"fault {name}: clear must be at most one of {CLEARS}")
        supported = (clears or {}).get(name, CLEARS)
        if clear and next(iter(clear)) not in supported:
            raise FaultError(f"fault {name}: clear {next(iter(clear))} is not supported for this fault; "
                             + (f"supported: {supported}" if supported else "it is persistent (no clear)"))
        for k, v in {**trig, **clear}.items():
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise FaultError(f"fault {name}: {k} must be a non-negative integer")
        if clear.get("count", 1) < 1 or clear.get("duration_us", 1) < 1:
            raise FaultError(f"fault {name}: a clear must be at least 1")
        params = d.get("params") or {}
        if not isinstance(params, dict):
            raise FaultError(f"fault {name}: params must be a mapping")
        bad = set(params) - allowed[name]
        if bad:
            raise FaultError(f"fault {name}: unknown params {sorted(bad)}; allowed {sorted(allowed[name])}")
        return cls(name, dict(trig), dict(clear), dict(params))


class FaultSchedule:
    """The fault state of one device. `allowed` maps fault names to their permitted parameters."""

    def __init__(self, specs: list[dict[str, Any]], allowed: dict[str, set[str]], log: EventLog,
                 one_shot: frozenset[str] = frozenset(), triggers: tuple[str, ...] = TRIGGERS,
                 clears: dict[str, tuple[str, ...]] | None = None):
        self.allowed = allowed
        self.log = log
        self.specs = [FaultSpec.from_dict(s, allowed, triggers, clears) for s in specs]
        for s in self.specs:  # an event fault (a reset) happens once unless its clear says otherwise
            if s.fault in one_shot and not s.clear:
                s.clear = {"count": 1}

    def update(self, t_us: int, **counters: int) -> None:
        """Advance every fault's state for the current simulation time and counters."""
        for s in self.specs:
            if s.state == PENDING:
                (key, n), = s.trigger.items()
                value = t_us if key == "at_us" else counters.get(key if key.startswith("after_") else key.replace("at_", "") + "s")
                if value is not None and value >= n:
                    s.state, s.activated_us = ACTIVE, t_us
                    self.log.add("FAULT_ACTIVATED", fault=s.fault, trigger=s.trigger, params=s.params)
            if s.state == ACTIVE and "duration_us" in s.clear and t_us - s.activated_us >= s.clear["duration_us"]:
                self._clear(s, "duration")

    def active(self, name: str) -> FaultSpec | None:
        for s in self.specs:
            if s.fault == name and s.state == ACTIVE:
                return s
        return None

    def apply(self, name: str) -> FaultSpec | None:
        """The active fault `name` (or None), counting one application; clears it when its count is used."""
        s = self.active(name)
        if s is None:
            return None
        s.applied += 1
        self.log.add("FAULT_APPLIED", fault=name, application=s.applied)
        if "count" in s.clear and s.applied >= s.clear["count"]:
            self._clear(s, "count")
        return s

    def clear(self, s: FaultSpec, why: str) -> None:
        """Clear an active fault (a device-side recovery); a fault already cleared stays as it is."""
        if s.state == ACTIVE:
            self._clear(s, why)

    def _clear(self, s: FaultSpec, why: str) -> None:
        s.state = CLEARED
        self.log.add("FAULT_CLEARED", fault=s.fault, reason=why, applications=s.applied)

    def summary(self) -> list[dict[str, Any]]:
        return [{"fault": s.fault, "trigger": s.trigger, "clear": s.clear, "params": s.params, "state": s.state,
                 "activated_us": s.activated_us, "applications": s.applied} for s in self.specs]
