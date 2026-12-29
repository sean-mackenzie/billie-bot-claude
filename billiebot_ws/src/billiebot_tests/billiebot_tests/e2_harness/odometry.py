"""What AN-05 (SW §16.5) gives for the intervals a driver really integrated, from its published messages (INC4B2-F05). Pure functions.

The driver polls at 30 Hz, but an interval lasts from one accepted encoder sample to the next: 22 to 44 ms were recorded on a busy
host, and more after a missed poll. The variance of a speed goes with 1/dt^2, so that 33 ms cannot be assumed. Here dt is the distance of
the stamps of two consecutive /odom messages, which are the times of the samples, and the counts are the change of /joint_states.
Neither comes from the variance that is checked.

An interval is used only when /base/status shows that nothing else lies in it. Every other one is returned with the reason.
"""

from __future__ import annotations

import math
from typing import NamedTuple, Sequence

RADIUS, COUNTS, WIDTH = 0.034, 2000, 0.31              # [m], per turn, [m]: SW §16.5, independent of the driver's code
COUNT = 2 * math.pi * RADIUS / COUNTS                  # [m]
SLIP, SIGMA_T = 0.05, 0.020 / math.sqrt(12)            # [m^1/2], [s]: the provisional coefficients of AN-05
LONGEST = 0.25                                         # [s] what the driver integrates in one piece (SW §13.9)
CLOCK = 0.001                                          # [s] the stamps are system time, which is disciplined; larger steps are not covered


class Status(NamedTuple):
    stamp: int                                         # [ns] of the latest accepted sample
    sequence: int
    valid: bool
    rejected: int
    resets: int
    instance: str = ""


class Pose(NamedTuple):
    stamp: int                                         # [ns]
    angles: tuple[float, float]                        # [rad] of the wheels


class Interval(NamedTuple):
    index: int                                         # of the message that ends it
    dt: float                                          # [s]
    counts: tuple[int, int]
    missed: int                                        # polls without a sample in it


def intervals(poses: Sequence[Pose], statuses: Sequence[Status]) -> tuple[list[Interval], list[tuple[int, str]]]:
    """(usable, [(index, why not)]) for each two consecutive messages."""
    at = {}
    for k, s in enumerate(statuses):
        if s.valid:
            at.setdefault(s.stamp, k)
    used, left = [], []
    for n in range(1, len(poses)):
        a, b = poses[n - 1], poses[n]
        dt = (b.stamp - a.stamp) * 1e-9
        i, j = at.get(a.stamp), at.get(b.stamp)
        if i is None or j is None:
            left.append((n, "no status with the stamp of the sample"))
            continue
        rows = statuses[i:j + 1]
        if not 0 < dt <= LONGEST:
            left.append((n, f"{dt:.4f} s is not integrated in one piece"))
        elif any(y.instance != x.instance or y.sequence != x.sequence + 1 for x, y in zip(rows, rows[1:])):
            left.append((n, "a status is missing"))
        elif any((s.rejected, s.resets) != (rows[0].rejected, rows[0].resets) for s in rows):
            left.append((n, "a sample was rejected or the counters were reset"))
        elif any(s.valid or s.stamp != a.stamp for s in rows[1:-1]):
            left.append((n, "another sample lies between"))
        else:
            turns = [(y - x) * COUNTS / (2 * math.pi) for x, y in zip(a.angles, b.angles)]
            if max(abs(x - round(x)) for x in turns) > 1e-3:
                left.append((n, f"not a whole number of counts: {turns}"))
            else:
                used.append(Interval(n, dt, (round(turns[0]), round(turns[1])), len(rows) - 2))
    return used, left


def speed(counts: tuple[int, int], dt: float) -> float:
    return sum(counts) * COUNT / 2 / dt


def variances(counts: tuple[int, int], dt: float) -> tuple[float, float]:
    """Of the linear [(m/s)^2] and the angular speed [(rad/s)^2]."""
    travel = [x * COUNT for x in counts]
    both = sum(SLIP ** 2 * abs(x) + COUNT ** 2 / 6 for x in travel) / dt ** 2
    v, w = sum(travel) / 2 / dt, (travel[1] - travel[0]) / WIDTH / dt
    return both / 4 + (v * SIGMA_T / dt) ** 2, both / WIDTH ** 2 + (w * SIGMA_T / dt) ** 2


def within(value: float, counts: tuple[int, int], dt: float, which: int = 0) -> bool:
    """The published variance lies between those of an interval CLOCK longer and one CLOCK shorter."""
    low, high = variances(counts, dt + CLOCK)[which], variances(counts, dt - CLOCK)[which]
    return low * (1 - 1e-9) <= value <= high * (1 + 1e-9)


__all__ = ["CLOCK", "COUNT", "Interval", "Pose", "Status", "intervals", "speed", "variances", "within"]
