"""What followed an asynchronous reset of the simulated Motor Nano, from the simulator's own events (OD-INC4B4-01, INC4B4-F01).

Times are milliseconds after the reset on the simulator's clock, which advances in steps of 1 ms. A driver decision is converted from
the monotonic clock of the kernel both processes share. What the driver or the supervisor concluded is not used to find any event."""

from __future__ import annotations

import json
import time
from typing import Any, Iterable

from .drivers import events
from .simulators import Simulator


def driver_decisions(output: str, offset_s: float) -> list[tuple[float, str]]:
    """(wall time, text) of the driver's decision log."""
    rows = [json.loads(line[line.index("{"):]) for line in output.splitlines() if '"decision"' in line]
    return [(r["monotonic"] + offset_s, r["decision"]) for r in rows]


def clock_offset() -> float:
    return time.time() - time.monotonic()


def after_reset(sim: Simulator, decisions: Iterable[tuple[float, str]] = ()) -> dict[str, Any]:
    """The stopped simulator's last reset by a fault. `poll`: the first `e` that the restarted controller answered, which is the first one
    that can show the reset. Commands are listed as executed, before and after it. None: there was no such event."""
    t0 = [t for t, e in events(sim, "RESET") if e["detail"]["reason"] == "fault"][-1]
    ms = lambda t: round((t - t0) * 1e3, 1)                                                        # noqa: E731
    rows = events(sim, "COMMAND", "REPLY", "REPLY_SUPPRESSED", "AUTO_STOP", "APPLICATION_START")
    later = [(ms(t), e["kind"], e["detail"]) for t, e in rows if t > t0]
    poll = next((t for t, kind, d in later if kind == "REPLY" and d["request"] == "e"), None)
    split = float("inf") if poll is None else poll
    motor = [(t, (int(d["argv1"] or 0), int(d["argv2"] or 0))) for t, kind, d in later if kind == "COMMAND" and d["cmd"] == "m"]
    zero = lambda request: request.startswith("m") and not any(c in "123456789" for c in request)  # noqa: E731    also a part of one
    counts = [(t, [int(x) for x in d["text"].split()]) for t, kind, d in later if kind == "REPLY" and d["request"] == "e"]
    turned = [t for (_, a), (t, b) in zip(counts, counts[1:]) if a != b]
    return {
        "application_start": next((t for t, kind, _ in later if kind == "APPLICATION_START"), None),
        "last_target_before": max((ms(t) for t, e in rows if t <= t0 and e["kind"] == "COMMAND" and e["detail"]["cmd"] == "m"
                                   and (e["detail"]["argv1"], e["detail"]["argv2"]) != ("0", "0")), default=None),
        "targets_before_poll": [x for x in motor if x[0] < split and x[1] != (0, 0)],
        "zeros_before_poll": [t for t, x in motor if t < split and x == (0, 0)],
        "poll": poll,
        "zeros_after_poll": [t for t, x in motor if t >= split and x == (0, 0)],
        "zeros_after_poll_as_received": [" ".join(x for x in ("m", d["argv1"], d["argv2"]) if x) for t, kind, d in later if kind == "COMMAND"
                                         and t >= split and d["cmd"] == "m" and (int(d["argv1"] or 0), int(d["argv2"] or 0)) == (0, 0)],
        "targets_after_poll": [x for x in motor if x[0] >= split and x[1] != (0, 0)],
        "zero_replies_sent": [t for t, kind, d in later if kind == "REPLY" and zero(d["request"]) and t >= split],
        "zero_replies_lost": [t for t, kind, d in later if kind == "REPLY_SUPPRESSED" and zero(d["request"]) and t >= split],
        "auto_stop_of_a_target": next((t for t, kind, d in later if kind == "AUTO_STOP" and d["moving_before"]), None),
        "last_measured_motion": turned[-1] if turned else None,
        "driver": [(ms(t), what) for t, what in decisions if t > t0],
    }
