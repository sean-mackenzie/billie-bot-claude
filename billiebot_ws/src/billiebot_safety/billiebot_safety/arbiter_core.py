"""Decision logic of motion_arbiter (SW §23.3; #89). No ROS, no clock of its own.

Output (IF-ROS-03) at every cycle:
  no lease in force                     zero, source NONE, lease_present false, envelope NONE
  lease, but nothing usable to forward  zero under the lease (its source, epoch, sequence, envelope), input_present false
  lease and an eligible input           the input scaled (AN-03) and stepped within the lease's limits, none above the
                                        configured and qualified ones
A zero is never delayed by the acceleration bound, and a tightened limit holds from the same cycle.

The lease is checked by the driver's own AuthorizationGate class, in this process, on this process's receipt times: the
arbiter relies on nothing the driver or the supervisor does with it.

What an input belongs to (OD-INC4-01). No velocity is invented: without an eligible input the output is zero.
  manual       the ManualCommand names the session, epoch and authorization interval it was formed under; all three must be
               those of the lease in force.
  navigation   /motion/cmd_nav is the standard unstamped Twist. What is known of a sample is its publication time, which
               DDS carries (source timestamp, this host's system clock). It is used only when published
                 after this process received the first lease of the interval in force (`_boundary`), and
                 at or after `output_valid_from` of a current NavigationCommandContext that names the lease's mission, epoch
                 and interval: only the producer can know when its pipeline stopped working on older intent.
               Emptying a queue would not show this: a sample published during a hold can still arrive after its release.
Input age counts from publication, and further on the monotonic clock. When the system clock is set back, samples look
older than the boundary and are refused until it catches up; a time in the future is refused.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping

from billiebot_base import diff_drive as dd
from billiebot_base.authorization import (ENV_NONE, ENV_ZERO, SOURCE_MANUAL, SOURCE_NAVIGATION, AuthorizationGate, Envelope,
                                          Lease)
from billiebot_base.driver_config import clamp

NO_ENVELOPE = Envelope(ENV_NONE, 0.0, 0.0, 0.0, 0.0, 0.0)
FUTURE_NS = 1_000_000                                # tolerated: two reads of one clock


@dataclass(frozen=True)
class ArbiterConfiguration:
    freshness: float
    validity: float
    context_age: float
    envelopes: Mapping[int, Envelope]                # configured and qualified
    wheel_separation: float
    host: str = ""


@dataclass(frozen=True)
class Input:
    v: float
    w: float
    published_ns: int                                # system clock
    received: float                                  # monotonic, minus the age known at receipt


@dataclass(frozen=True)
class Output:
    v: float = 0.0
    w: float = 0.0
    lease: Lease | None = None
    envelope: Envelope = NO_ENVELOPE
    scaled: bool = False
    input: Input | None = None
    input_age: float = math.nan
    reason: str = ""


class Arbiter:
    def __init__(self, cfg: ArbiterConfiguration):
        self.cfg = cfg
        self.gate = AuthorizationGate(cfg.freshness, cfg.validity)
        self._interval: tuple[Any, ...] | None = None
        self._boundary = 0
        self._clock = 0                              # highest system time seen [ns]
        self._input: Input | None = None
        self._context: tuple[Any, float] | None = None
        self._context_stamp: tuple[str, int] | None = None
        self._manual_stamp = 0
        self._last, self._last_t = (0.0, 0.0), 0.0         # command and instant of the last cycle
        self.refused: dict[str, int] = {}

    # -------------------------------------------------------------------------------- inputs
    def on_lease(self, lease: Lease, t: float, wall_ns: int) -> bool:
        """Returns whether authority changed, so that the output must not wait for the next cycle."""
        before = self._interval
        self.gate.on_lease(lease, t)
        self._follow(t, wall_ns)
        return self._interval != before

    def _follow(self, t: float, wall_ns: int) -> Lease | None:
        """Keeps the interval of the lease in force; everything held belongs to the interval it arrived in."""
        lease, _, interruptions, _ = self.gate.held(t)
        self._clock = max(self._clock, wall_ns)
        interval = None if lease is None else (lease.epoch, lease.interruption, lease.context(), lease.envelope.envelope_id == ENV_ZERO,
                                               interruptions)
        if interval != self._interval:
            self._interval, self._boundary, self._input, self._last = interval, self._clock, None, (0.0, 0.0)
        return lease

    def _refuse(self, why: str) -> None:
        self.refused[why] = self.refused.get(why, 0) + 1

    def _take(self, v: float, w: float, published_ns: int, t: float, wall_ns: int) -> bool:
        age = (wall_ns - published_ns) * 1e-9
        if not (math.isfinite(v) and math.isfinite(w)):
            self._refuse("not finite")
        elif published_ns > max(wall_ns, 0) + FUTURE_NS:
            self._refuse("published in the future")
        elif published_ns <= self._boundary:
            self._refuse("published before the interval in force")
        elif self._input is not None and published_ns <= self._input.published_ns:
            self._refuse("not newer than the last one")
        else:
            self._input = Input(v, w, published_ns, t - max(age, 0.0))
            return True
        return False

    def on_manual(self, m: Any, published_ns: int, t: float, wall_ns: int) -> None:
        lease = self._follow(t, wall_ns)
        stamp = m.header.stamp.sec * 1_000_000_000 + m.header.stamp.nanosec
        if lease is None or lease.source != SOURCE_MANUAL:
            self._refuse("manual not selected")
        elif (m.session_id, m.lease_epoch, m.interruption) != (lease.session_id, lease.epoch, lease.interruption):
            self._refuse("another session or interval")
        elif stamp <= self._manual_stamp and self._input is not None:
            self._refuse("operator input not newer than the last one")
        elif self._take(m.linear_velocity, m.angular_velocity, published_ns, t, wall_ns):
            self._manual_stamp = stamp

    def on_navigation(self, v: float, w: float, published_ns: int, t: float, wall_ns: int) -> None:
        lease = self._follow(t, wall_ns)
        if lease is None or lease.source != SOURCE_NAVIGATION:
            self._refuse("navigation not selected")
        elif (why := self._context_problem(lease, t)):
            self._refuse(why)
        elif published_ns < self._valid_from():
            self._refuse("published before the pipeline worked for this interval")
        else:
            self._take(v, w, published_ns, t, wall_ns)

    def on_context(self, m: Any, t: float) -> None:
        stamp = m.header.stamp.sec * 1_000_000_000 + m.header.stamp.nanosec
        if self._context_stamp is None or self._context_stamp[0] != m.instance_id or stamp > self._context_stamp[1]:
            self._context, self._context_stamp = (m, t), (m.instance_id, stamp)

    def _valid_from(self) -> int:
        s = self._context[0].output_valid_from
        return s.sec * 1_000_000_000 + s.nanosec

    def _context_problem(self, lease: Lease, t: float) -> str:
        if self._context is None or t - self._context[1] > self.cfg.context_age:
            return "no current navigation context"
        m = self._context[0]
        if not m.output_bound or self._valid_from() <= 0:
            return "navigation output not bound to an interval"
        if m.host != self.cfg.host or not m.host:
            return "navigation context of another host: its clock is not comparable"
        if (m.mission_id, m.lease_epoch, m.interruption) != (lease.mission_id, lease.epoch, lease.interruption):
            return "navigation context of another mission or interval"
        return ""

    # --------------------------------------------------------------------------------- cycle
    def cycle(self, t: float, wall_ns: int) -> Output:
        lease = self._follow(t, wall_ns)
        dt, self._last_t = min(max(t - self._last_t, 0.0), 0.1) if self._last_t > 0.0 else 0.0, t
        if lease is None:
            return Output(reason=self.gate.held(t)[3])
        own = self.cfg.envelopes.get(lease.envelope.envelope_id)
        envelope = clamp(lease.envelope, own) if own is not None else Envelope(ENV_ZERO, 0.0, 0.0, 0.0, 0.0, 0.0)
        if lease.source == SOURCE_NAVIGATION and self._input is not None and (why := self._context_problem(lease, t)):
            self._input = None                       # the context was withdrawn: what it vouched for goes with it
            self._refuse(why)
        i = self._input
        if i is None or t - i.received >= self.cfg.freshness - 1e-9:
            self._input = self._input if i is None else None
            self._last = (0.0, 0.0)
            return Output(lease=lease, envelope=envelope, reason="no current input")
        age = t - i.received
        if lease.envelope.envelope_id == ENV_ZERO:
            self._last = (0.0, 0.0)
            return Output(lease=lease, envelope=envelope, input=i, input_age=age, reason="motion is held")
        b, limits = self.cfg.wheel_separation, (envelope.wheel, envelope.linear, envelope.angular)
        v, w, s = dd.scale_to_limits(i.v, i.w, b, *limits)
        self._last = self._step((v, w), envelope, dt)
        return Output(*self._last, lease, envelope, s < 1.0, i, age)

    def _step(self, wanted: tuple[float, float], e: Envelope, dt: float) -> tuple[float, float]:
        """Bounded body acceleration along the straight line between the two commands, then the limits in force."""
        if wanted == (0.0, 0.0):
            return wanted
        dv, dw = wanted[0] - self._last[0], wanted[1] - self._last[1]
        k = min([1.0] + [a * dt / abs(d) for d, a in ((dv, e.linear_acceleration), (dw, e.angular_acceleration)) if abs(d) > a * dt])
        v, w = self._last[0] + k * dv, self._last[1] + k * dw
        s = dd.limit_scale(v, w, self.cfg.wheel_separation, e.wheel, e.linear, e.angular)
        return v * s, w * s


