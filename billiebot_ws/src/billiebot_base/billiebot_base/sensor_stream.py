"""Sensor Nano stream state (SW §12.2, §14.3-14.6; V2-MOB-007, V2-PWR-001, -006, -010). No ROS, no port.

Fed by one thread with complete lines and their host receipt times, in order. Every decision about a line
uses the time it was RECEIVED, not the time it is processed: a line received while the device was
settling stays a settling line however late it is taken from the queue, and also when `tick` has already
ended the settling time (INC3-F03). Such a line is watched for resets and the self-check failure and counted
in the totals; it is no evidence of the role, no measurement, and no part of a stream's or the device's health.

  CLOSED      no port
  SETTLING    settle time running since the open or since a detected reset; boot and self-check failures
              and further resets are watched, no measurement is given out
  VERIFYING   at least one `S` and three of the types I, M, B, P, all CRC-valid and in rising sequence,
              within the verification window
  STREAMING   measurements are given out
  LOST        no valid record for the link time-out, or the device is gone; a returning record starts
              SETTLING again
  FAULT_ROLE  verification failed. Terminal for the process, like a wrong Motor Nano
  FAULT       the device reported that its CRC self-check failed. Terminal for the process, from every state

A device that was verified and then falls silent during a later verification is LOST, not a wrong role.
A rejected record (CRC, format, range), a repeated sequence number, and a record taken from the queue
after its own freshness limit give no measurement and refresh nothing.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from . import sensor_protocol as sp

CLOSED, SETTLING, VERIFYING, STREAMING, LOST, FAULT, FAULT_ROLE = range(7)        # SensorNanoStatus LINK_*
STATE_NAMES = ("CLOSED", "SETTLING", "VERIFYING", "STREAMING", "LOST", "FAULT", "FAULT_ROLE")
FLT_ROLE = "FLT-ROLE-SENSOR"
ROLE_NOT_ATTEMPTED, ROLE_IN_PROGRESS, ROLE_VERIFIED, ROLE_FAILED = range(4)       # RoleVerification


@dataclass(frozen=True)
class Settings:
    """Driver defaults (P-PWR-03 and SW §14; provisional)."""
    settle_s: float = 3.0
    link_timeout_s: float = 3.0
    verify_window_s: float = 3.0                 # covers three `S` periods and one re-initialization pause
    verify_types: int = 3
    # B, S and I are the design's freshness limits. M and P have none (no consumer): five and three
    # nominal periods, reported per stream only.
    freshness_s: dict = field(default_factory=lambda: {"I": 0.1, "M": 0.5, "B": 1.0, "P": 1.5, "S": 3.0})
    nominal_hz: dict = field(default_factory=lambda: {"I": 50.0, "M": 10.0, "B": 5.0, "P": 2.0, "S": 1.0})
    required: tuple = ("B", "S", "I")            # their staleness or low rate degrades the status
    rate_window_s: float = 5.0
    low_rate_fraction: float = 0.7
    error_fraction: float = 0.01                 # rejected lines in the rate window
    stamp_limit_s: float = 0.05                  # host against device interval of successive B records
    battery_window_s: float = 0.200              # averaging interval of `B`


@dataclass(frozen=True)
class Measurement:
    type: str
    record: sp.Record
    receipt: float
    stamp: float                                 # estimated measurement time, same clock as receipt
    stamp_degraded: bool = False


@dataclass(frozen=True)
class StreamHealth:
    type: str
    fresh: bool
    rate: float
    age: float
    accepted: int


class SensorStream:
    def __init__(self, settings: Settings = Settings()):
        self.settings = settings
        self.state = CLOSED
        self.reason = "port not opened"
        self.role, self.role_reason = ROLE_NOT_ATTEMPTED, "port not opened"
        self.stats = sp.StreamStats()
        self.overlong = 0
        self.overflows = 0
        self.stale_drops = 0
        self.resets = 0
        self.generation = 0                      # one per settling: records of two generations are not continuous (OD-INC5-01)
        self.last_reject = ""
        self.self_check: tuple[sp.StatusRecord, float] | None = None
        self._since = math.nan                   # start of the current state
        self._eligible_from = math.inf           # receipt time from which records count: the end of the settling time
        self._ever_verified = False
        self._last_valid = -math.inf
        self._seen: dict[str, deque] = {t: deque() for t in sp.RECORD_TYPES}
        self._accepted = {t: 0 for t in sp.RECORD_TYPES}
        self._verified_types: set[str] = set()
        self._lines: deque[float] = deque()
        self._errors: deque[float] = deque()
        self._last_overflow = -math.inf
        self._last_battery: tuple[sp.Record, float] | None = None

    # ------------------------------------------------------------------------------- port events
    def opened(self, now: float) -> None:
        if self.state in (CLOSED, LOST):
            self._settle(now, "settling after the port was opened")

    def port_lost(self, now: float, why: str) -> None:
        if self.state not in (FAULT, FAULT_ROLE):
            self._lose(now, why)

    def not_opened(self, why: str) -> None:
        if self.state not in (FAULT, FAULT_ROLE):    # a terminal fault stays the reason
            self.reason = f"port not opened: {why}"

    def self_check_failed(self, receipt: float) -> None:
        if self.state != FAULT:
            self.state, self._since = FAULT, receipt
            self.reason = "the device reported that its CRC self-check failed: its framing cannot be trusted"

    def note_overlong(self, n: int, now: float) -> None:
        self.overlong += n
        for _ in range(n):
            self._error(now, "a line longer than the limit", now >= self._eligible_from)

    def note_overflow(self, n: int, now: float) -> None:
        self.overflows += n
        self._last_overflow = now

    # -------------------------------------------------------------------------------- lines
    def on_line(self, line: str, receipt: float, now: float) -> Measurement | None:
        """One line. `now` is the processing time (>= receipt)."""
        self.tick(receipt)
        if sp.is_self_check_failure(line):
            self.self_check_failed(receipt)
            return None
        if self.state in (CLOSED, FAULT, FAULT_ROLE):
            return None
        eligible = receipt >= self._eligible_from
        if eligible:
            self._lines.append(receipt)
        try:
            record = sp.parse_line(line)
        except sp.CrcError as exc:
            self.stats.note_crc_error()
            self._error(receipt, str(exc), eligible)
            return None
        except sp.ProtocolError as exc:
            self.stats.note_malformed()
            self._error(receipt, str(exc), eligible)
            return None
        kind = sp.record_type(record)
        event = self.stats.note_record(record, receipt)
        if event == sp.DUPLICATE:
            self._error(receipt, f"{kind} repeats sequence number {record.seq}", eligible)
            return None
        self._last_valid = receipt
        if event == sp.RESTART:
            self.resets += 1
            self._forget()
            self._settle(receipt, "settling after a device reset")
            return None
        if self.state == LOST:
            self._settle(receipt, "settling after records returned")
            return None
        if self.state == SETTLING or not eligible:
            return None
        if kind == "S":
            self.self_check = (record, receipt)
        self._accepted[kind] += 1
        self._seen[kind].append(receipt)
        degraded = self._stamp_degraded(record, receipt) if kind == "B" else False
        if self.state == VERIFYING:
            self._verified_types.add(kind)
            if "S" in self._verified_types and len(self._verified_types - {"S"}) >= self.settings.verify_types:
                self.state, self._since, self.reason = STREAMING, receipt, ""
                self.role, self.role_reason, self._ever_verified = ROLE_VERIFIED, "", True
            return None
        if now - receipt >= self.settings.freshness_s[kind]:
            self.stale_drops += 1
            self._error(receipt, f"{kind} waited {now - receipt:.2f} s in the queue")
            return None
        offset = 0.5 * self.settings.battery_window_s if kind == "B" else 0.0
        return Measurement(kind, record, receipt, receipt - offset, degraded)

    def _stamp_degraded(self, record: sp.Record, receipt: float) -> bool:
        last, self._last_battery = self._last_battery, (record, receipt)
        if last is None:
            return True                          # nothing to compare with
        device = ((record.t_us - last[0].t_us) % sp.UINT32_MODULUS) * 1e-6
        return abs((receipt - last[1]) - device) > self.settings.stamp_limit_s

    # ---------------------------------------------------------------------------------- time
    def tick(self, now: float) -> None:
        s = self.settings
        if self.state == SETTLING and now >= self._eligible_from:
            self.state, self._since = VERIFYING, self._eligible_from
            self.reason = "verifying the device role"
            self.role, self.role_reason = ROLE_IN_PROGRESS, "collecting records"
            self._verified_types = set()
        if self.state == VERIFYING and now - self._since >= s.verify_window_s:
            if self._ever_verified and self._last_valid < self._since:
                self._lose(now, "the records stopped again")
            else:
                got = ",".join(sorted(self._verified_types)) or "none"
                self.state, self._since = FAULT_ROLE, now
                self.role = ROLE_FAILED
                self.role_reason = f"valid record types in the verification window: {got}; required S and three of I, M, B, P"
                self.reason = f"{FLT_ROLE}: {self.role_reason}"
        if self.state == STREAMING and now - self._last_valid >= s.link_timeout_s:
            self._lose(now, f"no valid record for {s.link_timeout_s:g} s")
        for q in (*self._seen.values(), self._lines, self._errors):
            while q and now - q[0] > s.rate_window_s and (q is self._lines or q is self._errors or len(q) > 1):
                q.popleft()

    def _settle(self, now: float, why: str) -> None:
        self.state, self._since, self.reason = SETTLING, now, why
        self.generation += 1
        self._eligible_from = now + self.settings.settle_s
        self.role, self.role_reason = ROLE_IN_PROGRESS, why
        self._last_battery = None

    def _lose(self, now: float, why: str) -> None:
        self.state, self._since, self.reason = LOST, now, why
        self.role, self.role_reason = ROLE_NOT_ATTEMPTED, "link lost"
        self._forget()

    def _forget(self) -> None:
        self._last_battery = None
        self.self_check = None
        for q in self._seen.values():
            q.clear()

    def _error(self, now: float, why: str, eligible: bool = True) -> None:
        if eligible:
            self._errors.append(now)
            self.last_reject = why

    # -------------------------------------------------------------------------------- health
    def health(self, now: float) -> list[StreamHealth]:
        out = []
        for t in ("I", "M", "B", "P", "S"):
            q = self._seen[t]
            age = now - q[-1] if q else math.nan
            span = q[-1] - q[0] if len(q) > 1 else 0.0
            recent = bool(q) and age <= self.settings.rate_window_s
            out.append(StreamHealth(t, bool(q) and self.state == STREAMING and age < self.settings.freshness_s[t],
                                    (len(q) - 1) / span if span > 0 and recent else math.nan, age, self._accepted[t]))
        return out

    def bno_ok(self, now: float) -> bool:
        return (self.self_check is not None and self.self_check[0].bno_ok == 1
                and now - self.self_check[1] < self.settings.freshness_s["S"])

    def degradations(self, now: float) -> list[str]:
        """Why a STREAMING link is not fully healthy; empty in every other state."""
        if self.state != STREAMING:
            return []
        s, out = self.settings, []
        settled = now - self._since >= s.rate_window_s
        for h in self.health(now):
            if h.type not in s.required:
                continue
            if not h.fresh:
                out.append(f"{h.type} records are stale" if h.accepted else f"no {h.type} record received")
            elif settled:
                # The count over the window, not the spacing of what did arrive: a pause lowers it too.
                rate = sum(1 for t in self._seen[h.type] if now - t <= s.rate_window_s) / s.rate_window_s
                if rate < s.low_rate_fraction * s.nominal_hz[h.type]:
                    out.append(f"{h.type} rate is low ({rate:.1f} Hz, nominal {s.nominal_hz[h.type]:g} Hz)")
        if self.self_check is not None and self.self_check[0].bno_ok == 0:
            out.append("the device reports the IMU as failed (bno_ok = 0)")
        if self._errors and len(self._errors) > s.error_fraction * max(1, len(self._lines)):
            out.append(f"{len(self._errors)} lines rejected in the last {s.rate_window_s:g} s (last: {self.last_reject})")
        if now - self._last_overflow < s.rate_window_s:
            out.append("the receive queue overflowed: oldest lines dropped")
        return out
