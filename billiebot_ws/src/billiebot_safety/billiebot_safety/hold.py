"""Proximity hold and near-dog distance (SW §22.6, V2-SAF-016, V2-MSN-010; OD-INC4-03). No ROS, no mission state.

Distances are from the robot's CAD footprint. The hold begins with one valid position at or inside the enter distance.
It ends only through (a) valid positions beyond the release distance, without interruption, for the release time, or
(b) the operator's confirmation while no current valid position is inside the enter distance. Time alone, a lost or
stale position, a mission's end, a session change or a change of source end nothing. It is held in memory only.
"""

from __future__ import annotations

import math
from typing import Sequence

Point = tuple[float, float]


def distance_to_polygon(p: Point, polygon: Sequence[Point]) -> float:
    """0 inside or on the edge."""
    inside, best = False, math.inf
    for (x1, y1), (x2, y2) in zip(polygon, (*polygon[1:], polygon[0])):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            inside = not inside
        dx, dy = x2 - x1, y2 - y1
        length = dx * dx + dy * dy
        k = 0.0 if length == 0 else min(1.0, max(0.0, ((p[0] - x1) * dx + (p[1] - y1) * dy) / length))
        best = min(best, math.hypot(p[0] - x1 - k * dx, p[1] - y1 - k * dy))
    return 0.0 if inside else best


class ProximityHold:
    def __init__(self, enter: float, release: float, release_time: float, max_gap: float):
        """max_gap: longest time between two positions that still counts as continuous observation."""
        self.enter, self.release, self.release_time, self.max_gap = enter, release, release_time, max_gap
        self.active = False
        self.reason = ""
        self._clear_since: float | None = None
        self._last: tuple[float, float] | None = None        # (time, nearest distance) of the latest valid position

    def observe(self, t: float, distances: Sequence[float]) -> bool:
        """One observation at time t with the distance of every valid position in it (none: position not valid).
        Several positions that disagree are all respected: the nearest decides. Returns whether the state changed."""
        if not distances:
            self._clear_since = self._last = None
            return False
        d = min(distances)
        if self._last is not None and not 0.0 <= t - self._last[0] <= self.max_gap:
            self._clear_since = None
        self._last = (t, d)
        if d <= self.enter:
            self._clear_since = None
            changed, self.active = not self.active, True
            self.reason = f"dog {d:.2f} m from the footprint (hold at {self.enter:.2f} m)"
            return changed
        if not self.active:
            return False
        if d <= self.release:
            self._clear_since = None
            return False
        if self._clear_since is None:
            self._clear_since = t
        if t - self._clear_since >= self.release_time - 1e-9:
            self.active, self.reason, self._clear_since = False, "", None
            return True
        return False

    def nearest(self, t: float, max_age: float) -> float | None:
        """Distance of the latest valid position while it is current."""
        return self._last[1] if self._last is not None and t - self._last[0] <= max_age + 1e-9 else None

    def confirm_clear(self, t: float, max_age: float) -> str:
        """The operator's confirmation; returns why it is refused, or ''."""
        d = self.nearest(t, max_age)
        if d is not None and d <= self.enter:
            return f"a current valid position places the dog {d:.2f} m from the footprint"
        self.active, self.reason, self._clear_since = False, "", None
        return ""
