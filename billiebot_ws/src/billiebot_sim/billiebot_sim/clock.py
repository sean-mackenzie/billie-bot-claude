"""Controllable simulation clock (deterministic E1 tests; the E2 pump maps wall time onto it)."""

from __future__ import annotations


class SimClock:
    """Integer microseconds since the simulation started. Only moves forward, only when told to."""

    def __init__(self, start_us: int = 0):
        if start_us < 0:
            raise ValueError("start time must be non-negative")
        self._t = int(start_us)

    def now_us(self) -> int:
        return self._t

    def advance_to(self, t_us: int) -> None:
        if t_us < self._t:
            raise ValueError(f"simulation time cannot go backwards ({t_us} < {self._t})")
        self._t = int(t_us)
