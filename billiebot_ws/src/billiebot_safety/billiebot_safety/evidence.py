"""Watchdogs on received evidence (V2-SAF-015). All times are this host's monotonic clock.

A sample refreshes a watchdog only when its key (sequence, or stamp) is greater than the last one: a repeated, reordered
or latched old message refreshes nothing. After expiry the next sample only sets a new reference and the one after it
refreshes, so that a producer whose clock was set back can recover, and one frozen message cannot. On a transient-local
topic (`retained`) the first sample may have been published long ago and is also only a reference.

`latency` is what is known of the age at receipt (same-host stamp, or an age the producer states): it counts from
the start. An age of exactly the limit is still valid, as in the "max age" column of SW §23.4.

Two times are kept apart (INC4B-F02). `t` is always the present: whether a watchdog has expired is judged by it. `held` is how
long the sample may have waited in this process before it was looked at (ReceiptClock); it makes the sample older and never the
present earlier.
"""

from __future__ import annotations

import math
from typing import Any

from billiebot_base.encoder import MAX_INTEGRATION_GAP_S

EPS = 1e-9
SAMPLING_ERROR = 0.010              # [s] a sample is dated to the middle of its request, which lasts up to 0.020 s (P-MOB-08)
FUTURE = 0.002                      # [s] tolerated: two reads of one clock


class Watch:
    def __init__(self, limit: float, retained: bool = False):
        self.limit, self.retained = limit, retained
        self.value: Any = None                       # latest sample that refreshed the watchdog
        self._key: Any = None
        self._instance: Any = None
        self._acquired = -math.inf
        self._reference = False                      # the latest key is a reference that did not refresh

    def offer(self, value: Any, key: Any, t: float, latency: float = 0.0, instance: Any = None, held: float = 0.0) -> bool:
        """Returns whether the sample is new evidence."""
        if not (math.isfinite(latency) and latency >= 0.0):
            return False
        first = self._key is None or instance != self._instance
        after_expiry = not first and not self._reference and not self.fresh(t)
        if not first and key == self._key or not (first or after_expiry or key > self._key):
            return False
        self._key, self._instance = key, instance
        self._reference = after_expiry or (first and self.retained)
        if self._reference:
            return False
        self.value, self._acquired = value, t - held - latency
        return True

    def age(self, t: float) -> float:
        """math.inf before the first sample."""
        return t - self._acquired

    def fresh(self, t: float) -> bool:
        return self.age(t) <= self.limit + EPS

    def current(self, t: float) -> Any:
        return self.value if self.fresh(t) else None


class Wheels:
    """The encoder measurements behind BaseStatus, each counted once (INC4-F05).

    Status messages are not measurements: the driver publishes one per cycle, also without a new sample. A measurement is
    identified by the driver process and the header stamp, the time of the latest accepted encoder sample. It is dated twice:
    receipt minus the age the driver states, which leaves out the transport, and by its stamp on the system clock both nodes
    share. The older date counts. A stamp in the future gives no date.

    Stationary measurements belong together only if the wheels were measured all the time between them: same process, no
    Motor Nano reset, no rejected sample, not further apart than the driver measures in one interval, and no status missing or
    out of order in between (INC4B-F03): a missing one may have been the one that reported motion. The sequence shows only that
    nothing was hidden; what was measured is still told by the stamp.

    A status that brings no new measurement has to be explained, or the pair ends with it (INC4B2-F03):
      * a missed poll hides nothing, because the driver measures across it and its next sample counts everything since the last
        one. It is recognized by all that the driver says of one: not valid, no wheel value, the stamp and the counts of
        resets and rejections of the last sample, and an age that has grown since the last status and that this stamp can have;
      * a claimed measurement that is not finite or shows motion under a stamp that does not advance, and an invalid status
        with anything else than the above, contradict themselves: what the wheels did is unknown (`moving` None);
      * standing wheels under a repeated or older stamp are no news of motion, but the driver never says so twice of one sample: the
        measurement before it stays known and is no longer the first of a pair.
    The age a driver states and the age of its stamp here are of one sample (INC4B3-F02). The stated one may be smaller, by the transport of
    the message, and not larger by more than SAMPLING_ERROR; that holds for a new measurement and for the last one after a missed poll.
    What BaseStatus cannot show is the interval a measurement covers. That it begins at the last accepted sample is the driver's
    contract (SW §13.9: a sample that is only a new reference is not reported as a measurement); a longer one than
    MAX_INTEGRATION_GAP_S is never joined."""

    def __init__(self, limit: float):
        self.limit = limit
        self.moving: bool | None = None              # of the latest measurement
        self._instance, self._stamp, self._breaks, self._sequence = "", 0, None, 0
        self._at = self._previous = -math.inf        # its date; date of the stationary one directly before it
        self._first = False                          # it may be the first of a pair
        self._age = math.inf                         # stated in the last status

    def offer(self, m: Any, stamp_ns: int, moving: bool | None, t: float, latency: float, held: float = 0.0, usable: bool = True) -> bool:
        """Every status of the driver, in the order received; usable: it refreshed the status watchdog. latency: age of the stamp
        now; held: see above. Returns whether the message brought a new, dated, current measurement."""
        if m.instance_id != self._instance:
            self._instance, self._stamp, self._sequence = m.instance_id, 0, 0
            self._forget()
        follows = m.status_sequence == self._sequence + 1
        self._sequence = max(self._sequence, m.status_sequence)
        if not follows or not usable or not m.instance_id.strip():
            self._forget()
        if not usable or not m.instance_id.strip():
            return False
        breaks, before, self._age = (m.resets_detected, m.rejected_samples), self._age, m.measurement_age
        dated = latency >= -FUTURE and 0.0 <= m.measurement_age <= latency + SAMPLING_ERROR      # false for a NaN
        if not m.measured_valid:
            missed = (stamp_ns == self._stamp and breaks == self._breaks and all(map(math.isnan, m.measured_cpf))
                      and dated and before + EPS < m.measurement_age)
            if not missed:
                self._forget()
            return False
        if moving is None or stamp_ns <= self._stamp:
            self._first, self._previous = False, -math.inf
            if moving is not False:
                self._forget()
            return False
        self._stamp = stamp_ns
        age = max(m.measurement_age + held, latency)
        broken, self._breaks = breaks != self._breaks, breaks
        if not dated or age > self.limit + EPS or t - age <= self._at:
            self._forget()
            return False
        joined = self._first and self.moving is False and not moving and not broken and t - age - self._at <= MAX_INTEGRATION_GAP_S + EPS
        self._previous = self._at if joined else -math.inf
        self.moving, self._at, self._first = moving, t - age, True
        return True

    def _forget(self) -> None:
        self.moving, self._previous = None, -math.inf

    def current(self, t: float) -> bool:
        return self.moving is not None and t - self._at <= self.limit + EPS

    def stationary(self, t: float, since: float = -math.inf) -> float | None:
        """Date of the second of two adjoining stationary measurements, both taken after `since` and both still within the age
        limit; None: not shown."""
        pair = self.current(t) and self._previous > max(since + SAMPLING_ERROR, -math.inf) and t - self._previous <= self.limit + EPS
        return self._at if pair else None


class ReceiptClock:
    """Receipt times when the process itself was held up. They date evidence; decisions are made at the present time.

    `tick` is called periodically. When it finds a gap, what arrives until the next regular tick may have been waiting
    in a queue since the gap began and is dated to that instant: a backlog is never taken for current evidence."""

    def __init__(self, t: float, period: float, tolerance: float = 0.1):
        self.period, self.tolerance = period, tolerance
        self._tick, self._floor = t, None

    def tick(self, t: float) -> bool:
        """Returns whether a gap was found."""
        gap = t - self._tick > self.period + self.tolerance
        self._floor = self._tick if gap else None
        self._tick = t
        return gap

    def receipt(self, t: float) -> float:
        if t - self._tick > self.period + self.tolerance:
            return self._tick
        return t if self._floor is None else self._floor
