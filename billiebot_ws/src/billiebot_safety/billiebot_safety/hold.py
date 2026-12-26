"""Proximity hold and near-dog distance (SW §22.6, V2-SAF-016, V2-MSN-010; OD-INC4-03). No ROS, no mission state.

Distances are from the robot's CAD footprint. The hold begins with one valid position at or inside the enter distance.
It ends only through (a) valid positions beyond the release distance, without interruption, for the release time, or
(b) the operator's confirmation while no current valid position is inside the enter distance. Time alone, a lost or
stale position, a mission's end, a session change or a change of source end nothing. It is held in memory only.
"""

from __future__ import annotations

import math
from typing import Mapping, Sequence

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
    """Two uses of a position, with different demands (INC4-F03).

    Protection: one valid position is enough, also the first after an interruption (`reference`). Every view (relative, map)
    keeps its latest position until that is `max_gap` old; the nearest of them counts. A message without a position, or with
    one of the other view only, does not make an earlier one disappear.
    Clearance: needs uninterrupted observation, so a reference never contributes to it."""

    def __init__(self, enter: float, release: float, release_time: float, max_gap: float):
        """max_gap: longest time between two positions that still counts as continuous observation; age limit of a position."""
        self.enter, self.release, self.release_time, self.max_gap = enter, release, release_time, max_gap
        self.active = False
        self.reason = ""
        self._clear_since: float | None = None
        self._clear_last = -math.inf                         # evidence time of the latest position used for clearance
        self._views: dict[int, tuple[float, float]] = {}     # view -> (evidence time, distance)

    def observe(self, t: float, distances: Sequence[float] | Mapping[int, float], times: Mapping[int, float] | None = None,
                reference: bool = False) -> bool:
        """One observation received at t: the distance of every valid position in it, by view, with the time of its evidence
        (default: t). None: position not valid. Returns whether the hold changed."""
        seen = dict(distances) if isinstance(distances, Mapping) else dict(enumerate(distances))
        times = dict.fromkeys(seen, t) if times is None else times
        for view, d in seen.items():
            old = self._views.get(view)
            if old is None or t - old[0] > self.max_gap or (d < old[1] if reference else times[view] >= old[0]):
                self._views[view] = (times[view], d)
        if seen and (d := min(seen.values())) <= self.enter:
            self._clear_since = None
            changed, self.active = not self.active, True
            self.reason = f"dog {d:.2f} m from the footprint (hold at {self.enter:.2f} m)"
            return changed
        near = self.nearest(t, self.max_gap)
        if not self.active or not seen or near is None or near <= self.release:
            self._clear_since = None
            return False
        if reference:
            return False
        at = min(times.values())
        if self._clear_since is None or not 0.0 <= at - self._clear_last <= self.max_gap:
            self._clear_since = at
        self._clear_last = at
        if at - self._clear_since >= self.release_time - 1e-9:
            self.active, self.reason, self._clear_since = False, "", None
            return True
        return False

    def nearest(self, t: float, max_age: float) -> float | None:
        """Smallest distance of the valid positions that are current."""
        return min((d for at, d in self._views.values() if t - at <= max_age + 1e-9), default=None)

    def confirm_clear(self, t: float, max_age: float) -> str:
        """The operator's confirmation; returns why it is refused, or ''."""
        d = self.nearest(t, max_age)
        if d is not None and d <= self.enter:
            return f"a current valid position places the dog {d:.2f} m from the footprint"
        self.active, self.reason, self._clear_since = False, "", None
        return ""
