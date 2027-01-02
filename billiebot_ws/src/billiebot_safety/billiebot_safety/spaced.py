"""When a cycle may try again to write a record. No ROS."""

from __future__ import annotations

import math
import time
from typing import Callable

RETRY = 1.0                                          # [s] from the end of a failed write to the next attempt


class Spaced:
    """Attempts to write a record from a cycle. After one that failed the next waits RETRY: writes to a slow and failing disk, one after the other,
    would leave the process no time to answer the operator. What must be on record before it counts (a grant, a clear) is written at once."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock, self._next = clock, -math.inf

    def __call__(self, save: Callable[[], bool]) -> bool:
        """False: this attempt failed. True: on record, or not due."""
        if self.clock() < self._next:
            return True
        ok = save()
        self._next = -math.inf if ok else self.clock() + RETRY
        return ok
