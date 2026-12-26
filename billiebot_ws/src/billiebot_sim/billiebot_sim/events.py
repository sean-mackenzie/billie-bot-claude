"""Structured simulator event history (scenario evidence; ICP §18.3 raw-result reference).

Every event carries the simulation time at which it happened, the device, a kind and details. The
history is deterministic for a deterministic scenario: it contains no wall-clock time. The E2 pump
records the wall-clock mapping separately.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable


@dataclass(frozen=True)
class Event:
    t_us: int
    device: str
    kind: str
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"t_us": self.t_us, "device": self.device, "kind": self.kind, "detail": self.detail}


# Event kinds that mark behaviour outside the committed firmware's defined behaviour or a modelling
# substitution. A scenario that produces one is flagged; tests assert their absence where it matters.
UNDEFINED_BEHAVIOUR = "UNDEFINED_BEHAVIOUR"
UNMODELED_SIDE_EFFECT = "UNMODELED_SIDE_EFFECT"


class EventLog:
    def __init__(self, device: str, clock: Callable[[], int]):
        self.device = device
        self._clock = clock
        self.events: list[Event] = []

    def now_us(self) -> int:
        return self._clock()

    def add(self, kind: str, **detail: Any) -> Event:
        ev = Event(self._clock(), self.device, kind, detail)
        self.events.append(ev)
        return ev

    def of_kind(self, *kinds: str) -> list[Event]:
        return [e for e in self.events if e.kind in kinds]

    def as_dicts(self) -> list[dict[str, Any]]:
        return [e.as_dict() for e in self.events]


def write_jsonl(events: Iterable[Event], path: Path) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for e in events:
            fh.write(json.dumps(e.as_dict(), sort_keys=True) + "\n")
