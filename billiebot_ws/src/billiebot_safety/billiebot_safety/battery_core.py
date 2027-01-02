"""Battery conversion, validity and policy (SW §15.3 to §15.7, AN-06, AN-07; #44; OD-INC5-01 to -03). No ROS, no files, no clock.

Input: raw counts of the Sensor Nano (IF-ROS-11), the only source of a voltage, and the link state (IF-ROS-12), which can take
validity away and never supplies a value. `t` is the present on this host's monotonic clock.

A record is identified by (driver instance, stream generation, device sequence). It is evidence once: a repeated, reordered or
late one, and one from an earlier generation or driver process, refreshes nothing. It is dated to the middle of its averaging
interval: receipt minus the age of its stamp, or minus the time it may have waited here, whichever makes it older. From then on
only the monotonic clock ages it. A stamp in the future gives no date, so a clock set back stops the evidence.

Validity
  UNKNOWN      no valid record since the start, or the stream is settling after a connection, a reset or a recovery
  VALID        the latest record is usable and at most 1.0 s old
  STALE        the latest valid record is older than that
  INVALID      count at 0 or 1023, voltage outside the plausible range, or (when characterized) a step that persists
  UNAVAILABLE  the driver reports LOST, FAULT or FAULT_ROLE, or its status is no longer received

What cannot be recognized: a floating input at a plausible voltage, a drifting reference, a ground offset, a changed resistor,
partial power (SW §15.5). A value that does not change is reported as a suspicion and never as a fault (OD-INC5-02).

Order of events: before a record is looked at, the time that has passed is. A gap ends validity once, whichever of the record, the link status
and the timer is handled first after it.

Filter: the median of the latest 25 records, which must be the 25 consecutive ones of the last 5 s (OD-INC5-01, OD-INC5B-03, OD-INC5B2-02). Two
rules, and both must hold.
  Every interval is 0.2 s, give or take half of it (0.1 to 0.3 s, limits included). The Sensor Nano sends a record at the first pass of its loop at which
    0.2 s have gone since the last one, and counts from there (sensor_nano.ino, loop()): on its own clock the interval is 0.2 s and the
    rest of that pass, never two of them that make up for each other. Its clock is taken to deviate by 2 % at most. A lost, damaged or refused record therefore
    makes 0.39 s or more and is always outside; an interval below 0.1 s is no schedule of that device. The sequence number cannot show it, because all
    kinds of records share it.
  The whole, 24 intervals of 0.2 s: within half an interval on the clock of the device (2 % for its deviation), so that a small deviation of every
    interval does not add up; and within one interval by the dates of this host, for the delay of the transport at either end.
The clock of the device decides, 32 bits with its wrap; a delay on the way to this host changes nothing in it. Where one of two records has no device
time this host's dates decide, with the same half interval; a stamp marked as degraded changes nothing here, because its device time is good.
A broken interval ends the filter at once: no filtered voltage, no NORMAL, and every persistence that needs it starts again. The window begins anew with the
record after the gap: 25 of them, then the full time of the state, about 15 s until NORMAL. The latest reading stays valid and no loss is
counted: whether a voltage is known and whether nothing is missing from the last 5 s are two questions.

Policy (Figure SW-14). Evaluated at records, never between them. Every condition below is inclusive (<=) and must hold at every
record of its time without a gap longer than the freshness limit; the time runs from the measurement time of the first record
that meets it, and a gap, a loss of validity or a new stream starts it again.
  filtered voltage   median of the 25 records of the last 5 s; exists only while none of them is missing (above)
  NORMAL             filtered > warning for the warning persistence time
  WARNING            filtered <= warning for 10 s; latched
  CRITICAL           filtered <= critical for 5 s, or unfiltered <= critical - margin for 1 s, also before the filter is filled; latched
  SHUTDOWN_REQUESTED in CRITICAL: filtered <= shutdown, or the hold time has passed since CRITICAL was entered, in whichever process; when that
                     time is not known, the hold time counts as passed. It is not known either when the history before this process is not:
                     the battery may have been critical already then, and a restart gives no new hold time (OD-INC5B2-03)
Loss of validity or an unfilled filter turns NORMAL into NO_DATA; the latched states stay. Nothing here resets a latch.

The policy needs accepted calibration, a resolved policy and a known history. Without one of them voltage and validity are still
reported, and the state is NO_DATA or the latched one: a nominal or overridden conversion is a diagnostic and must neither
clear nor create protection history.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from statistics import median
from typing import Any, Mapping

from .power_record import critical_event, interval_name

UNKNOWN, VALID, STALE, INVALID, UNAVAILABLE = range(5)                                   # PowerStatus VALIDITY_*
VALIDITY_NAMES = ("UNKNOWN", "VALID", "STALE", "INVALID", "UNAVAILABLE")
NOMINAL, ACCEPTED, OVERRIDE = range(3)                                                   # PowerStatus CALIBRATION_BASIS_*
NO_DATA, NORMAL, WARNING, CRITICAL, SHUTDOWN = range(5)                                  # PowerStatus POLICY_*
POLICY_NAMES = ("NO_DATA", "NORMAL", "WARNING", "CRITICAL", "SHUTDOWN_REQUESTED")
LINK_CLOSED, LINK_SETTLING, LINK_VERIFYING, LINK_STREAMING, LINK_LOST, LINK_FAULT, LINK_FAULT_ROLE = range(7)
LINK_NAMES = ("CLOSED", "SETTLING", "VERIFYING", "STREAMING", "LOST", "FAULT", "FAULT_ROLE")
COUNTS = 1024                                        # AN-06: the converter's transfer function
FULL_SCALE = 1023
EPS = 1e-6                                           # [s] resolution of the arithmetic on times
EPS_V = 1e-6                                         # [V] far below the 0.01 count a record resolves: equality is not lost to rounding
FUTURE = 0.002                                       # [s] tolerated: two reads of one clock


def convert(adc_mean: float, reference: float, ratio: float) -> float:
    """AN-06: pack voltage [V] of a mean count."""
    return adc_mean / COUNTS * reference * ratio


@dataclass(frozen=True)
class Settings:
    ratio: float
    reference: float
    basis: int
    uncertainty: float                               # [V] bound in force
    minimum: float
    maximum: float
    freshness: float
    link_age: float                                  # maximum age of the driver's status
    window: float
    records: int
    warning_time: float
    critical_time: float
    deep_time: float
    # None: deliberately unresolved
    warning: float | None = None
    critical: float | None = None
    shutdown: float | None = None
    hold: float | None = None
    margin: float | None = None
    policy_problem: str = "battery policy not resolved"      # '': resolved, with its derivation
    step: float | None = None
    step_time: float | None = None
    frozen_time: float | None = None

    @property
    def calibrated(self) -> bool:
        return self.basis in (ACCEPTED, OVERRIDE)


@dataclass(frozen=True)
class Record:
    """One IF-ROS-11 message; `latency` is the age of its stamp when it is looked at."""
    adc_mean: float
    instance: str
    generation: int
    sequence: int
    stamp_ns: int
    crc_valid: bool = True
    stamp_degraded: bool = False
    device_time_us: int | None = None                # clock of the Sensor Nano, 32 bits


@dataclass
class History:
    """What is latched since the last verified power-cycle or battery-service boundary. `boundary` is its identity; '' means that
    no boundary is known, and then neither is what happened before (OD-INC5-03)."""
    boundary: str = ""
    warning: bool = False
    critical: bool = False
    problem: str = ""
    shutdown: bool = False                           # requested
    critical_since: float | None = field(default=None, compare=False)        # on this host's monotonic clock; None: not known
    resolves: str = ""                               # the critical event of the supervisor's record that the service at the boundary came after (power_record)
    interval: str = field(default="", compare=False)                         # name of the time since that service, also when the boundary is no longer known; '': by the boundary

    @property
    def named_interval(self) -> str:
        return self.interval or interval_name(self.boundary, self.resolves)

    @property
    def event(self) -> str:
        """The name of the critical battery, the same in the file and in every status; '' while there is none."""
        return critical_event(self.named_interval) if self.critical else ""

    def key(self) -> tuple:
        """What must be on record."""
        return self.warning, self.critical, self.shutdown

    @property
    def established(self) -> bool:
        return bool(self.boundary) and not self.problem


@dataclass(frozen=True)
class Status:
    validity: int
    reasons: tuple[str, ...]
    policy: int
    policy_established: bool
    warning: bool
    critical: bool
    voltage: float                                   # NaN unless VALID
    filtered: float                                  # NaN unless VALID and the filter is filled
    age: float
    record: Record | None                            # latest valid one
    losses: int

    def key(self) -> tuple:
        """What counts as a change that is published at once."""
        return self.validity, self.policy, self.warning, self.critical, self.losses, math.isnan(self.filtered)


@dataclass
class _Run:
    """How long a condition has held at every record, in measurement time."""
    since: float | None = None

    def update(self, holds: bool, at: float) -> float:
        if not holds:
            self.since = None
            return -1.0
        if self.since is None:
            self.since = at
        return at - self.since


@dataclass
class Counters:
    accepted: int = 0
    repeated: int = 0                                # repeated, reordered, or of an earlier stream
    undated: int = 0                                 # stamp in the future, or older than a record may be
    implausible: int = 0
    suspicious_steps: int = 0
    breaks: int = 0                                  # intervals that ended a filter window; the readings were valid


def _between(a: tuple[float, int | None, float], b: tuple[float, int | None, float]) -> tuple[float, float | None]:
    """[s] from one record to a later one: by the dates of this host, and on the clock of the device, None when one of them has none."""
    return b[0] - a[0], None if a[1] is None or b[1] is None else (b[1] - a[1]) % 2**32 * 1e-6


class Battery:
    def __init__(self, settings: Settings, history: History, t: float):
        self.settings, self.history, self.counters = settings, history, Counters()
        self.losses = 0
        self._instance, self._generation, self._sequence, self._stamp = "", 0, -1, 0
        self._old: set[str] = set()
        self._link: tuple[str, int, int] = ("", LINK_CLOSED, 0)
        self._link_sequence, self._link_at = 0, -math.inf
        self._validity, self._why = UNKNOWN, "no valid record since the start"
        self._record: Record | None = None
        self._at = -math.inf                         # measurement time of the latest valid record
        self._voltage = math.nan
        self._window: deque[tuple[float, int | None, float]] = deque(maxlen=settings.records)       # (date, device time, voltage)
        self._runs = {k: _Run() for k in ("normal", "warning", "critical", "deep")}
        self._normal = False
        self._step_from: float | None = None
        self._same: tuple[float, float] | None = None        # (count, since)
        self.frozen = False

    # ------------------------------------------------------------------------------------- input
    def on_link(self, instance: str, sequence: int, state: int, generation: int, t: float, held: float = 0.0) -> None:
        """IF-ROS-12. A status that does not advance is not looked at again."""
        if instance in self._old or (instance == self._link[0] and sequence <= self._link_sequence):
            return
        self._adopt(instance, generation, t)
        self._link, self._link_sequence, self._link_at = (instance, state, generation), sequence, t - held
        self.tick(t)

    def on_record(self, r: Record, t: float, latency: float, held: float = 0.0) -> bool:
        """Returns whether the record is new valid evidence."""
        s = self.settings
        self.tick(t)                                 # a gap in front of this record ended what was before it
        if r.instance in self._old or (r.instance == self._instance and r.generation < self._generation) or not r.instance:
            self.counters.repeated += 1
            return False
        self._adopt(r.instance, r.generation, t)
        if r.sequence <= self._sequence or r.stamp_ns <= self._stamp:
            self.counters.repeated += 1
            return False
        if not math.isfinite(latency) or latency < -FUTURE or max(latency, held) > s.freshness + EPS:
            self.counters.undated += 1
            return False
        self._sequence, self._stamp = r.sequence, r.stamp_ns
        at = t - max(latency, held, 0.0)
        v = convert(r.adc_mean, s.reference, s.ratio) if math.isfinite(r.adc_mean) else math.nan
        problem = self._problem(r, v)
        if problem:
            self.counters.implausible += 1
            self._lose(INVALID, problem)
            return False
        if self._suspicious(v, at):                  # one odd record is no evidence; only a persisting step is a finding
            self.counters.suspicious_steps += 1
            return False
        if self._link_problem(t):                    # a record still on its way
            self.tick(t)
            return False
        self.counters.accepted += 1
        self._record, self._at, self._voltage = r, at, v
        self._validity, self._why = VALID, ""
        self._freeze(r.adc_mean, at)
        self._extend((t - max(latency, 0.0), r.device_time_us, v))
        self._evaluate(v, at)
        self.tick(t)
        return self._validity == VALID

    def tick(self, t: float) -> None:
        """What the passing of time changes: validity ends, the hold time in CRITICAL ends."""
        s, h = self.settings, self.history
        problem = self._link_problem(t)
        if problem and (problem[0] == UNAVAILABLE or self._validity != UNKNOWN):
            self._lose(*problem)
        elif self._validity == VALID and t - self._at > s.freshness + EPS:
            self._lose(STALE, f"the latest valid record is older than {s.freshness:g} s")
        if h.critical and not h.shutdown and s.hold is not None and not s.policy_problem \
                and (h.critical_since is None or t - h.critical_since >= s.hold - EPS):
            h.shutdown = True

    # ------------------------------------------------------------------------------------ output
    def status(self, t: float) -> Status:
        self.tick(t)
        s, h = self.settings, self.history
        valid = self._validity == VALID
        filtered = self._filtered() if valid else math.nan
        reasons = [self._why] if self._why else []
        if s.basis != ACCEPTED:
            reasons.append("not calibrated for operation: " + ("nominal conversion constants" if s.basis == NOMINAL else "temporary override in effect"))
        if s.policy_problem:
            reasons.append(s.policy_problem)
        if not h.established:
            reasons.append(h.problem or "no verified power-cycle or battery-service boundary: earlier warnings are not known")
        if valid and math.isnan(filtered):
            reasons.append("the voltage filter is not filled")
        if self.frozen:
            reasons.append(f"the count has not changed for {s.frozen_time:g} s: suspected, not shown, to be frozen")
        if h.critical:
            policy = SHUTDOWN if h.shutdown else CRITICAL
        elif h.warning:
            policy = WARNING
        else:
            policy = NORMAL if self._normal and valid else NO_DATA
        return Status(self._validity, tuple(reasons), policy, not s.policy_problem, h.warning, h.critical, self._voltage if valid else math.nan,
                      filtered, t - self._at if self._record is not None else math.nan, self._record, self.losses)

    # ---------------------------------------------------------------------------------- internals
    def _link_problem(self, t: float) -> tuple[int, str] | None:
        """What the link state takes away at this time."""
        _, link, generation = self._link
        if generation < self._generation:            # it describes the stream before: the records of the new one speak
            link = LINK_STREAMING
        if link in (LINK_LOST, LINK_FAULT, LINK_FAULT_ROLE):
            return UNAVAILABLE, f"the Sensor Nano driver reports {LINK_NAMES[link]}"
        if self._record is not None and t - self._link_at > self.settings.link_age + EPS and math.isfinite(self._link_at):
            return UNAVAILABLE, f"no Sensor Nano status for {self.settings.link_age:g} s"
        if link in (LINK_SETTLING, LINK_VERIFYING):
            return UNKNOWN, f"the Sensor Nano stream is {LINK_NAMES[link]}"
        return None

    def _adopt(self, instance: str, generation: int, t: float) -> None:
        """A new driver process or stream generation, whichever topic shows it first: nothing received before continues."""
        if instance == self._instance and generation <= self._generation:
            return
        if self._instance and instance != self._instance:
            self._old.add(self._instance)
        first = not self._instance
        self._instance, self._generation, self._sequence, self._stamp = instance, generation, -1, 0
        if self._link[0] != instance:
            self._link, self._link_sequence, self._link_at = (instance, LINK_CLOSED, generation), 0, t
        self._voltage, self._step_from, self._same = math.nan, None, None
        if not first:
            self._lose(UNKNOWN, "a new Sensor Nano stream: no valid record of it yet")

    def _lose(self, validity: int, why: str) -> None:
        if self._validity == VALID:
            self.losses += 1
        self._validity, self._why = validity, why
        self._window.clear()
        self._normal, self._same, self.frozen = False, None, False
        for r in self._runs.values():
            r.since = None

    def _problem(self, r: Record, v: float) -> str:
        s = self.settings
        if not r.crc_valid:
            return "the record's CRC was not verified"
        if not math.isfinite(v) or not 0.0 <= r.adc_mean <= FULL_SCALE:
            return "count outside the converter's range"
        if r.adc_mean <= 0.0 or r.adc_mean >= FULL_SCALE:
            return f"count at the end of the range ({r.adc_mean:g})"
        if not s.minimum - EPS_V <= v <= s.maximum + EPS_V:
            return f"voltage outside the plausible range {s.minimum:g} to {s.maximum:g} V"
        return ""

    def _suspicious(self, v: float, at: float) -> bool:
        """A step larger than the loads can cause, from the latest accepted value of this stream. Off while not characterized."""
        s = self.settings
        if s.step is None or s.step_time is None or math.isnan(self._voltage) or abs(v - self._voltage) <= s.step + EPS_V:
            self._step_from = None
            return False
        if self._step_from is None:
            self._step_from = at
        if at - self._step_from >= s.step_time - EPS:
            self._lose(INVALID, "an implausible voltage step persists")
        return True

    def _freeze(self, count: float, at: float) -> None:
        if self._same is None or self._same[0] != count:
            self._same = count, at
        self.frozen = self.settings.frozen_time is not None and at - self._same[1] >= self.settings.frozen_time - EPS

    def _extend(self, new: tuple[float, int | None, float]) -> None:
        """One more record of the window, or the first one of a new window when the interval before it is not one of the schedule."""
        interval = self.settings.window / self.settings.records
        if self._window:
            took, device = _between(self._window[-1], new)
            if abs((took if device is None else device) - interval) > interval / 2 + EPS:
                self._window.clear()                 # `_evaluate` finds no filtered voltage and starts the persistence times again
                self.counters.breaks += 1
        self._window.append(new)

    def _filtered(self) -> float:
        """The median, or NaN: not the complete set of records of the window. Its single intervals have been judged by `_extend`."""
        s, w = self.settings, self._window
        if len(w) < s.records:
            return math.nan
        interval = s.window / s.records
        nominal = s.window - interval
        took, device = _between(w[0], w[-1])
        if device is not None and abs(device - nominal) > interval / 2 + EPS:
            return math.nan
        if abs(took - nominal) > interval * (0.5 if device is None else 1.0) + EPS:
            return math.nan
        return median(v for *_, v in w)

    def _evaluate(self, v: float, at: float) -> None:
        s, h = self.settings, self.history
        if s.basis != ACCEPTED or s.policy_problem:
            return
        f = self._filtered()
        known = not math.isnan(f)
        run = self._runs
        deep = run["deep"].update(v <= s.critical - s.margin + EPS_V, at) >= s.deep_time - EPS
        critical = run["critical"].update(known and f <= s.critical + EPS_V, at) >= s.critical_time - EPS
        warning = run["warning"].update(known and f <= s.warning + EPS_V, at) >= s.warning_time - EPS
        if run["normal"].update(known and f > s.warning + EPS_V, at) >= s.warning_time - EPS and h.established:
            self._normal = True                      # until validity or the filter ends or a warning is latched: a short dip changes nothing
        if not known:
            self._normal = False
        if (deep or critical) and not h.critical:
            h.critical, h.critical_since = True, at if h.established else None       # not known what was before: nor since when
        if warning:
            h.warning = True
        if h.critical and known and f <= s.shutdown + EPS_V:
            h.shutdown = True


def settings(snap: Mapping[str, Any]) -> Settings:
    """From the verified snapshot. A value that must exist and does not is an error; an unresolved policy is not."""
    values, effective = snap["shared"]["values"], snap["shared"]["effective_values"]
    active = (snap["host"].get("override") or {}).get("active") or {}

    def get(pid: str, required: bool = True) -> float | None:
        rec, x = values.get(pid), effective.get(pid)
        if rec is None or rec["status"] != "ESTABLISHED" or x is None:
            if required:
                raise ValueError(f"not established in the configuration: {pid}")
            return None
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not (math.isfinite(x) and x > 0):
            raise ValueError(f"{pid}: expected a finite value > 0")
        return float(x)
    constants = ("power.battery_divider_ratio", "power.adc_reference_voltage")
    layers = ["temporary_override" if p in active else values[p]["layer"] for p in constants]
    basis = ACCEPTED if set(layers) == {"accepted_calibration"} else OVERRIDE if "temporary_override" in layers and "nominal" not in layers else NOMINAL
    policy = snap["status"].get("battery_policy") or {"state": "", "reason": "battery policy status missing from the snapshot"}
    p = "power.policy."
    return Settings(
        ratio=get(constants[0]), reference=get(constants[1]), basis=basis,
        uncertainty=get("power.uncertainty.characterized" if basis == ACCEPTED else "power.uncertainty.uncharacterized"),
        minimum=get("power.plausible.minimum"), maximum=get("power.plausible.maximum"),
        freshness=get("safety.freshness.power_measurement"), link_age=get("safety.freshness.sensor_status"),
        window=get(p + "filter_window"), records=int(get(p + "filter_records")), warning_time=get(p + "warning_persistence"),
        critical_time=get(p + "critical_persistence"), deep_time=get(p + "deep_excursion_time"),
        warning=get(p + "warning_threshold", False), critical=get(p + "critical_threshold", False), shutdown=get(p + "shutdown_threshold", False),
        hold=get(p + "shutdown_hold_time", False), margin=get(p + "deep_excursion_margin", False),
        policy_problem="" if policy["state"] == "SATISFIED" else policy["reason"] or "battery policy not resolved",
        step=get("power.plausible.maximum_step", False), step_time=get("power.plausible.step_persistence", False),
        frozen_time=get("power.frozen_detection_time", False))
