"""The file of the battery monitor as its other reader sees it, and the names of a critical battery and of a shutdown (INC5-F04; OD-INC5B3-01, -02). No ROS.

Two processes keep a record of a critical battery: the monitor its history (`power_history`, the only writer of this file), the supervisor its latch. Either may have
missed the last thing before a crash. The supervisor therefore reads the file of the monitor itself, from the state directory both are given, and does not wait for the
monitor to start or to answer.

What ends the duty to shut down is a battery service AFTER the critical state. No clock can show that: the date may be set, the time since the start of the host ends with
it, and an older file that is healthy looks like a newer one. So a service is on record only when its boundary names the event it came after (`resolves`): the identity of
the latch, which nobody can write before the event. A readable file, a new name of a boundary, a mark, a rebound or a start of any process says nothing of the kind.

    format 3 = format 2 + `resolves`. A file of format 2 names no event.

A critical battery has one name in every record and message, whoever finds it and however often (INC5-F04-F). It comes from the service interval: the time from one verified
service to the next, which can have one critical battery only, as nothing but a service ends it. The file names the interval from its start on, before anything is critical, and
the name stays when the boundary is no longer known. The monitor states the name of the event in its status as well, for a reader that cannot read the file just then. So a
supervisor that lost its own record, or a monitor that finds the battery critical once more, speaks of the same event; the one after a service has another name.

    format 4 = format 3 + `interval`. In an older file it follows from boundary and `resolves`, for every reader alike.

`shutdown` is the monitor's own request, explicit and on record. It is no statement about the time, which `critical_since` gives when it is known (INC5-F04-E).

Only the isolated test representation of a verified service writes that name. No operational function does, as with the boundary itself (OD-INC4C-03).
"""

from __future__ import annotations

import hashlib
import json
import math
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from . import host_clock

FORMATS = {"billiebot.power_history/4": ("resolves", "interval"), "billiebot.power_history/3": ("resolves",), "billiebot.power_history/2": ()}
#                                                      what each adds to the common keys; the first one is written
FORMAT, FILE = next(iter(FORMATS)), "power_history.json"
FLAGS = ("warning", "critical", "shutdown", "open")
TEXTS = ("boundary", "host_start")
KEYS = ("format", *TEXTS, *FLAGS, "critical_since")
EVERY = 0.25                                             # [s] from the end of one look at the file to the next


def digest(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def parse(text: str) -> dict[str, Any]:
    """The verified body, in the current format. ValueError, KeyError or TypeError: not trustworthy."""
    doc = json.loads(text)
    added = FORMATS.get(doc["format"])
    if added is None:
        raise ValueError("unknown format")
    body = {k: doc[k] for k in (*KEYS, *added)}
    since = body["critical_since"]
    if doc["sha256"] != digest(body) or not all(isinstance(body[k], str) for k in (*TEXTS, *added)) or not all(isinstance(body[k], bool) for k in FLAGS) \
            or not (since is None or type(since) in (int, float) and math.isfinite(since)):
        raise ValueError("digest or content mismatch")
    resolves = body.get("resolves", "")
    return {"resolves": resolves, "interval": interval_name(body["boundary"], resolves), **body}


def interval_name(boundary: str, resolves: str) -> str:
    """Of an interval that no file has named yet: by the service it began with and the event that this service came after."""
    return f"{boundary}|{resolves}"


def critical_event(interval: str) -> str:
    """The name of the critical battery of an interval."""
    return f"FLT-PWR-CRITICAL in {interval}"


def event(code: str, time_ns: int) -> str:
    """The identity of what a latch stands for: the name that a verified service gives it, and that of an event nobody else has named."""
    return f"{code}@{time_ns}"


def request_number(of: str, start: str) -> int:
    """The identity of a shutdown: of what made it necessary, on this start of the host. The same cause gives the same number again when the record of the request is lost,
    another one never does, whatever was counted before. It is no count: numbers are compared for equality."""
    return int.from_bytes(hashlib.sha256(f"{of}|{start}".encode()).digest()[:8], "big") >> 1 or 1


@dataclass(frozen=True)
class Reading:
    known: bool = False                                  # there is a trustworthy file
    problem: str = ""
    boundary: str = ""
    resolves: str = ""
    critical: bool = False
    critical_since: float | None = None                  # on the clock of this process; None: not known
    shutdown: bool = False                               # the monitor has requested the shutdown for it
    event: str = ""                                      # name of the critical battery; '' while there is none


def read(path: Path, clock: Callable[[], float], since_start: Callable[[], float], host_start: Callable[[], str]) -> Reading:
    """It changes nothing on the disk."""
    try:
        body = parse(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return Reading(problem=f"{type(exc).__name__}: {exc}")
    since = host_clock.from_record(body["critical_since"], body["host_start"], clock(), since_start(), host_start())
    critical = body["critical"]
    return Reading(True, "", body["boundary"], body["resolves"], critical, since if critical else None, critical and body["shutdown"], critical_event(body["interval"]) if critical else "")


class Reader:
    """Looks at the file in a thread of its own, every EVERY seconds and at once for a decision that asks (INC5-F04-D). A record can appear at any time, also after the
    monitor has ended and long after a healthy one was read, so there is no last look. A disk that hangs costs a decision the time it allows, and no more."""

    def __init__(self, read_now: Callable[[], Reading], every: float = EVERY):
        self._read, self._every, self._cv = read_now, every, threading.Condition()
        self._asked = self._done = 0
        self._latest: Reading | None = None
        threading.Thread(target=self._run, name="power-record", daemon=True).start()

    def __call__(self, wait: float) -> Reading | None:
        """The newest reading, None before the first; it returns at once. wait > 0: one that begins now, if it ends within that time."""
        with self._cv:
            if wait > 0:
                self._asked += 1
                mine = self._asked
                self._cv.notify_all()
                self._cv.wait_for(lambda: self._done >= mine, wait)
            return self._latest

    def _run(self) -> None:
        while True:
            with self._cv:
                self._cv.wait_for(lambda: self._asked > self._done, self._every)
                mine = self._asked
            try:
                got = self._read()
            except Exception as exc:  # noqa: BLE001 - whatever is wrong with this file, the next look must take place
                got = Reading(problem=f"{type(exc).__name__}: {exc}")
            with self._cv:
                self._latest, self._done = got, mine
                self._cv.notify_all()
