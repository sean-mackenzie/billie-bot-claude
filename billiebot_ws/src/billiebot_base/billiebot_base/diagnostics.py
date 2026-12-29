"""Writes diagnostic records without ever making their producer wait (OD-INC4C-02). No ROS.

The serial thread appends to a bounded queue and goes on; a thread of its own turns the records into text and hands them to the logger. If the
logger is slower than the records come, or blocks, records are lost and counted, and the next line that is written says how many.
"""

from __future__ import annotations

import json
import math
import threading
from collections import deque
from dataclasses import asdict, is_dataclass
from typing import Any, Callable, Iterable

SIZE = 128


def _plain(x: Any) -> Any:
    if isinstance(x, float):
        return round(x, 6) if math.isfinite(x) else None
    if is_dataclass(x):
        return _plain(asdict(x))
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    return [_plain(v) for v in x] if isinstance(x, (list, tuple)) else x


class DiagnosticWriter:
    def __init__(self, write: Callable[[str], None], size: int = SIZE):
        self._write, self._size = write, size
        self._queue: deque[dict] = deque()
        self._ready, self._end = threading.Event(), False
        self.lost = self._told = 0
        self._thread = threading.Thread(target=self._run, name="diagnostics", daemon=True)
        self._thread.start()

    def offer(self, records: Iterable[dict]) -> None:
        """Never waits. One producer."""
        for r in records:
            if len(self._queue) >= self._size:
                self.lost += 1
            else:
                self._queue.append(r)
                self._ready.set()

    def _run(self) -> None:
        while True:
            self._ready.wait()
            self._ready.clear()
            while self._queue:
                r = _plain(self._queue.popleft())
                if (lost := self.lost) != self._told:
                    r["records_lost_before"], self._told = lost - self._told, lost
                try:
                    self._write(json.dumps(r))
                except Exception:                            # a diagnosis that cannot be written is lost, and nothing else
                    self.lost += 1
            if self._end:
                return

    def close(self, timeout_s: float = 1.0) -> None:
        self._end = True
        self._ready.set()
        self._thread.join(timeout_s)
