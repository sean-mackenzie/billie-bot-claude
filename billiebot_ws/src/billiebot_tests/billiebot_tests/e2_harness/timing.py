"""The separate instants of one stop or one motion fault, each with its clock and observer (OD-INC4-04, OD-INC4-05).

Pure functions on recorded data; Chain.timing() and the fault tests supply it. Nothing here is a verdict of the software under
test, except where a name says so. All times are system time of the one container [s].

A stop:
  event                        what ends authority: last valid message, kill, request
  revocation_published         first lease without a source                                     supervisor's stamp
  arbiter_lease_expired        first command without a lease                                    arbiter's stamp
  arbiter_zero_published       first zero command                                               arbiter's stamp
  driver_inhibited_reported    first status that is not ACTIVE                                  received by the test
  last_nonzero_executed        last non-zero `m`                                                simulator, 1 ms steps
  zero_executed                first `m 0 0` after it                                           simulator
  zero_ok_delivered            the reply to that zero. It says that the line was parsed         simulator
  firmware_auto_stop           strictly more than 500 ms after the last `m` of any value         simulator
  first_stationary_sample      end of the first encoder interval below 1 count/frame            simulator's `e` replies
  second_stationary_sample     end of the next one, if it is stationary as well                 simulator's `e` replies
  supervisor_confirmed_sample  the measurement on which a live supervisor confirmed             driver's stamp, supervisor's statement
  supervisor_confirmation      its publication                                                  supervisor's stamp
Physical cessation is not observed by anything in this environment, and the wheel is a synthetic model.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Sequence

FRAME, STILL = 0.033, 1.0                              # [s], [count/frame]
STEPS = 0.002                                          # [s] 1 ms steps at both ends of an interval
RESOLUTION = 0.003                                     # [s] of a duration between two replies: 1 ms steps at both ends, and the request's length
UNCERTAINTY = {
    "simulator": "1 ms steps; wall time of its start plus simulated time",
    "stamps": "taken when the sender builds the message; delivery not included",
    "received": "includes DDS delivery and the test's own scheduling",
    "encoder sample of the driver": "middle of the request, at most 10 ms from the reading",
    "event": "a kill or a request is stamped before the call, a last message before it is published"}
Interval = tuple[float, float, float, float]           # begin, end, left, right [count/frame]


def intervals(replies: Iterable[tuple[float, float, str, str]]) -> list[Interval]:
    """Encoder intervals from the `e` replies the simulator recorded: (executed, delivered, request, reply)."""
    out, before = [], None
    for t, _, request, reply in replies:
        parts = reply.split()
        if request != "e" or len(parts) != 2:
            continue
        counts = int(parts[0]), int(parts[1])
        if before is not None and t > before[0]:
            k = FRAME / (t - before[0])
            out.append((before[0], t, (counts[0] - before[1][0]) * k, (counts[1] - before[1][1]) * k))
        before = t, counts
    return out


def stationary(rows: Sequence[Interval], after: float, before: float = math.inf) -> tuple[float | None, float | None]:
    """Ends of the first stationary interval after an instant, and of the first two that adjoin. One count in a frame of 33.3 ms is
    0.99 count/frame and passes the driver's limit; with 1 ms steps the same frame may read 33 ms, hence 1.00. An interval is
    therefore taken as up to STEPS longer than recorded."""
    rows = [r for r in rows if after < r[1] < before]
    still = [max(abs(r[2]), abs(r[3])) * (r[1] - r[0]) / (r[1] - r[0] + STEPS) < STILL for r in rows]
    first = next((r[1] for r, s in zip(rows, still) if s), None)
    second = next((b[1] for a, b, s, u in zip(rows, rows[1:], still, still[1:]) if s and u and b[0] == a[1]), None)
    return first, second


def sustained(rows: Sequence[Interval], after: float, holds, seconds: float) -> dict[str, float] | None:
    """The first run of adjoining intervals that all satisfy `holds(left, right)` and last `seconds` together: the boundaries of
    its first interval and the end of the interval that completes it, within RESOLUTION. This is when evidence exists, whoever looks
    at it. The driver measures the same duration on its own clock and may need one interval more."""
    begin: Interval | None = None
    for r in rows:
        if r[1] <= after:
            continue
        if not holds(r[2], r[3]):
            begin = None
            continue
        begin = begin or r
        if r[1] - begin[0] >= seconds - RESOLUTION:
            return {"first_interval_begin": begin[0], "first_interval_end": begin[1], "evidence_complete": r[1]}
    return None


def auto_stop(trace, stops: Sequence[float], after: float, before: float = math.inf) -> tuple[float | None, float | None]:
    """(first auto-stop after an instant, its distance from the last `m` executed before it)."""
    stop = next((t for t in stops if after <= t < before), None)
    last = max((t for t, c, _ in trace if c == "m" and stop is not None and t <= stop), default=None)
    return stop, None if last is None else stop - last


class Criteria:
    """Comparisons with a bound: as written, and apart from it with a stated diagnostic allowance."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str, float], dict[str, Any]] = {}

    def add(self, name: str, stage: str, bound: float, value: float | None, allowance: float = 0.0, ref: Any = None) -> None:
        row = self.rows.setdefault((name, stage, round(bound, 4)), {
            "criterion": name, "stage": stage, "bound": round(bound, 4), "diagnostic_bound": round(bound + allowance, 4), "values": [], "refs": []})
        row["values"].append(None if value is None else round(value, 4))
        row["refs"].append(ref)

    def report(self) -> list[dict[str, Any]]:
        out = []
        for row in self.rows.values():
            seen = [(v, r) for v, r in zip(row["values"], row["refs"]) if v is not None]
            worst = max(seen, default=(None, None), key=lambda x: x[0])
            ok = [v is not None and v <= row["bound"] for v in row["values"]]
            within = [v is not None and v <= row["diagnostic_bound"] for v in row["values"]]
            out.append({**row, "trials": len(ok), "met_trials": sum(ok), "literal": "MET" if all(ok) else "NOT MET",
                        "within_diagnostic_bound": all(within), "maximum": worst[0], "maximum_ref": worst[1]})
        return out

    def properties(self) -> dict[str, str]:
        """For the JUnit record. The text begins with the literal result."""
        return {f"criterion {r['criterion']}: {r['stage']} <= {r['bound']:.3f}":
                f"{r['literal']} {r['met_trials']}/{r['trials']} max {r['maximum']} {r['values']}"
                + ("" if r["diagnostic_bound"] == r["bound"] else f"; within {r['diagnostic_bound']:.3f} (diagnostic only): "
                   + ("yes" if r["within_diagnostic_bound"] else "no")) for r in self.report()}


__all__ = ["Criteria", "RESOLUTION", "UNCERTAINTY", "auto_stop", "intervals", "stationary", "sustained"]
