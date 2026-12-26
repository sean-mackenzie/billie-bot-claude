"""The separate instants of one stop or one motion fault, each with its clock and observer (OD-INC4-04, OD-INC4-05).

Pure functions on recorded data; Chain.timing() and the fault tests supply it. Nothing here is a verdict of the software under
test, except where a name says so. All times are system time of the one container [s].

A stop:
  event                        what ends authority: last valid message, kill, request
  revocation_published         first lease without a source                                     supervisor's stamp
  arbiter_lease_expired        first command without a lease                                    arbiter's stamp
  arbiter_zero_published       first zero command                                               arbiter's stamp
  driver_inhibited             the driver leaves ACTIVE                                         driver's own monotonic clock
  driver_inhibited_reported    first status that is not ACTIVE                                  received by the test
  last_nonzero_executed        last non-zero `m`                                                simulator, 1 ms steps
  zero_executed                first `m 0 0` after it                                           simulator
  zero_ok_delivered            the reply to that zero. It says that the line was parsed         simulator
  firmware_auto_stop           strictly more than 500 ms after the last `m` of any value         simulator
  first_stationary_sample      end of the first encoder interval strictly below 1 count/frame   simulator's `e` replies
  second_stationary_sample     end of the next one, if it is stationary as well                 simulator's `e` replies
  supervisor_confirmed_sample  the measurement on which a live supervisor confirmed             driver's stamp, supervisor's statement
  supervisor_confirmation      its publication                                                  supervisor's stamp

A motion fault (the stamp of a BaseStatus is the time of an encoder sample and says nothing about when somebody decided):
  first_interval_begin, _end   first encoder interval of the unbroken evidence                  simulator's `e` replies
  evidence_complete            end of the interval with which it lasts the required time        simulator's `e` replies
  driver_sample                encoder sample of the status that first reports the fault        driver's stamp, middle of the request
  driver_detected              the driver's own decision                                        driver's monotonic clock
  driver_inhibited             it leaves ACTIVE (absent when it was not)                        driver's monotonic clock
  driver_status_received       that status                                                      received by the test
  zero_executed, supervisor_latch, latch_published                                              as above; supervisor's system time

Comparisons are strict and use what was recorded: intervals are whole microseconds of simulated time, speeds are exact fractions,
bounds are compared in nanoseconds. One count in 33 ms is 1 count/frame and not stationary; 299 ms are not 300 ms. Rounding is
for display only. A bound that lies within the uncertainty of a value makes the trial INCONCLUSIVE in a column of its own; it
changes no literal result.
Physical cessation is not observed by anything in this environment, and the wheel is a synthetic model.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Callable, Iterable, NamedTuple, Sequence

FRAME_US, STILL = 33_000, 1                            # one PID frame [us]; [count/frame]
MAX_INTERVAL_US = 250_000                              # what the driver measures in one piece (SW §13.9); a longer gap is no evidence
UNCERTAINTY = {
    "simulator": "1 ms steps; wall time of its start plus simulated time",
    "stamps": "taken when the sender builds the message; delivery not included",
    "received": "includes DDS delivery and the test's own scheduling",
    "encoder sample of the driver": "middle of the request, at most 10 ms from the reading; not a decision time",
    "decisions of the driver and the supervisor": "their monotonic clock, one for all processes of the host; converted with its offset to "
                                                  "system time, which is read at both ends of the run (clock_offset_s)",
    "event": "a kill or a request is stamped before the call, a last message before it is published"}
#: [s] of a comparison between two processes: a simulator step, or the reading of a second clock. Within the simulator's own
#: time (auto_stop_after_last_m) there is none.
ACROSS = 0.001


class Interval(NamedTuple):
    begin: float
    end: float
    left: Fraction                                     # [count/frame]
    right: Fraction
    us: int                                            # its length in simulated time


def intervals(replies: Iterable[tuple[float, float, str, str]]) -> list[Interval]:
    """Encoder intervals from the `e` replies the simulator recorded: (executed, delivered, request, reply). Its times are whole
    microseconds added to one start time; at this size a float is exact to 0.24 us, so rounding a difference restores them."""
    out, before = [], None
    for t, _, request, reply in replies:
        parts = reply.split()
        if request != "e" or len(parts) != 2:
            continue
        counts = int(parts[0]), int(parts[1])
        if before is not None and 0 < (us := round((t - before[0]) * 1e6)) <= MAX_INTERVAL_US:
            out.append(Interval(before[0], t, *(Fraction((counts[i] - before[1][i]) * FRAME_US, us) for i in (0, 1)), us))
        before = t, counts
    return out


def stationary(rows: Sequence[Interval], after: float, before: float = math.inf) -> tuple[float | None, float | None]:
    """Ends of the first interval after an instant in which both wheels are strictly below 1 count/frame, and of the first two
    such intervals that adjoin."""
    rows = [r for r in rows if after < r.end < before]
    still = [max(abs(r.left), abs(r.right)) < STILL for r in rows]
    first = next((r.end for r, s in zip(rows, still) if s), None)
    second = next((b.end for a, b, s, u in zip(rows, rows[1:], still, still[1:]) if s and u and b.begin == a.end), None)
    return first, second


def sustained(rows: Sequence[Interval], after: float, holds: Callable[[Fraction, Fraction], bool], seconds: float) -> dict[str, float] | None:
    """The first run of adjoining intervals that all satisfy `holds(left, right)` and last `seconds` together: the boundaries of
    its first interval, the end of the interval that completes it, and how long it lasts by then. This is when evidence exists,
    whoever looks at it. The driver measures the same duration between the middles of its own requests and may need one interval
    more or less."""
    need, begin, last, lasts = round(seconds * 1e6), None, None, 0
    for r in rows:
        if r.end <= after:
            continue
        if not holds(r.left, r.right):
            begin = None
            continue
        if begin is None or r.begin != last.end:
            begin, lasts = r, 0
        last, lasts = r, lasts + r.us
        if lasts >= need:
            return {"first_interval_begin": begin.begin, "first_interval_end": begin.end, "evidence_complete": r.end, "evidence_lasts": lasts * 1e-6}
    return None


def auto_stop(trace, stops: Sequence[float], after: float, before: float = math.inf) -> tuple[float | None, float | None]:
    """(first auto-stop after an instant, its distance from the last `m` executed before it)."""
    stop = next((t for t in stops if after <= t < before), None)
    last = max((t for t, c, _ in trace if c == "m" and stop is not None and t <= stop), default=None)
    return stop, None if last is None else round((stop - last) * 1e6) * 1e-6


def nanoseconds(seconds: float) -> int:
    """For comparisons: a sum such as 0.1 + 0.2 is not 0.3, and no value here is known to a nanosecond."""
    return round(seconds * 1e9)


class Criteria:
    """Comparisons with a bound: as written, on the unrounded value; apart from it what the uncertainty leaves open, and what a
    stated diagnostic allowance would give."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str, int], dict[str, Any]] = {}

    def add(self, name: str, stage: str, bound: float, value: float | None, allowance: float = 0.0, ref: Any = None, uncertainty: float = 0.0) -> None:
        row = self.rows.setdefault((name, stage, nanoseconds(bound)), {
            "criterion": name, "stage": stage, "bound": bound, "diagnostic_bound": bound + allowance, "values": [], "refs": [], "uncertainty": []})
        row["values"].append(value)
        row["refs"].append(ref)
        row["uncertainty"].append(uncertainty)

    def report(self) -> list[dict[str, Any]]:
        out = []
        for row in self.rows.values():
            seen = [(v, r) for v, r in zip(row["values"], row["refs"]) if v is not None]
            worst = max(seen, default=(None, None), key=lambda x: x[0])
            bound, wide = nanoseconds(row["bound"]), nanoseconds(row["diagnostic_bound"])
            ok = [v is not None and nanoseconds(v) <= bound for v in row["values"]]
            within = [v is not None and nanoseconds(v) <= wide for v in row["values"]]
            open_ = [k for k, (v, u) in enumerate(zip(row["values"], row["uncertainty"]))
                     if v is not None and u > 0 and nanoseconds(v - u) <= bound < nanoseconds(v + u)]
            out.append({**row, "trials": len(ok), "met_trials": sum(ok), "literal": "MET" if all(ok) else "NOT MET", "inconclusive_trials": open_,
                        "within_diagnostic_bound": all(within), "maximum": worst[0], "maximum_ref": worst[1]})
        return out

    def properties(self) -> dict[str, str]:
        """For the JUnit record. The text begins with the literal result."""
        show = lambda v: None if v is None else round(v, 6)                                         # noqa: E731
        return {f"criterion {r['criterion']}: {r['stage']} <= {r['bound']:.3f}":
                f"{r['literal']} {r['met_trials']}/{r['trials']} max {show(r['maximum'])} {[show(v) for v in r['values']]}"
                + (f"; INCONCLUSIVE within +-{max(r['uncertainty']) * 1e3:.1f} ms: trials {r['inconclusive_trials']}" if r["inconclusive_trials"] else "")
                + ("" if r["diagnostic_bound"] == r["bound"] else f"; within {r['diagnostic_bound']:.3f} (diagnostic only): "
                   + ("yes" if r["within_diagnostic_bound"] else "no")) for r in self.report()}


__all__ = ["ACROSS", "Criteria", "Interval", "UNCERTAINTY", "auto_stop", "intervals", "nanoseconds", "stationary", "sustained"]
