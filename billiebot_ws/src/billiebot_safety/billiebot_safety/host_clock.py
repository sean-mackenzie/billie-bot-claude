"""A point in time that another process of the same host can use. No ROS.

The clock that runs since the start of the host, with the identity of that start. No setting of the date changes it, and after another start of the
host a point of the former one means nothing."""

from __future__ import annotations

import time
from pathlib import Path


def since_start() -> float:
    """[s] since the start of this host, suspension included; no setting of the date changes it."""
    return time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC))


def host_start() -> str:
    """Identity of the start of this host; '' when there is none, and then no time of another process is comparable."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return ""


def to_record(t: float | None, clock: float, since: float) -> float | None:
    """A point on the clock of this process, for a record. clock, since: both clocks now."""
    return None if t is None else since - (clock - t)


def from_record(point: float | None, start: str, clock: float, since: float, current: str) -> float | None:
    """The point on the clock of this process; None: not known, also after another start of the host or when it lies ahead."""
    if point is None or not start or start != current or point > since:
        return None
    return clock - (since - point)
