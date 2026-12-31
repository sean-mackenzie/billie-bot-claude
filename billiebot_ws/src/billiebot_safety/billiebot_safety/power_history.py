"""What the battery policy has latched, kept over restarts (SW §15.6 item 5, §15.7; V2-PWR-008; OD-INC5-03, OD-INC5B-02).

One JSON file with its own digest, replaced atomically. It belongs to a boundary: the power cycle or battery service since
which it is complete. Software cannot observe either on this hardware, so nothing in the operational software creates, changes or
removes a boundary: not a restart, not a recovered voltage, not a new session, clock or directory. A file that is missing or not
trustworthy therefore means "not known", never "nothing happened": the monitor then reports `history_established` false,
and no operational mode is authorized. The first boundary of a real robot needs a trustworthy indication and an owner
decision that do not exist yet.

How a restart recognizes that something may be missing. A write that fails, or never happens because the process ends first, leaves the older
file and no trace. So the trace is made beforehand: the monitor marks the file `open`, on the disk, before it says that the history is known,
and only an orderly end that has written everything closes it. A file found open was in use when its monitor ended:
  - without a critical latch: what was latched last is not known. The history is not established, now and after every further restart, until
    a new boundary. A crash, a kill and a cut of the power all do this; nothing tells them from a lost warning, or from a critical battery whose
    record was not finished. This file alone then says nothing about a shutdown. The supervisor's record may: it has the latch and the time, and sees to the
    request (supervisor_core, INC5-F04). If that record was not finished either, the two cases cannot be told apart.
  - with a critical latch: nothing stronger can be missing but the request for the shutdown. It counts as made.
The time in CRITICAL is kept as a point on the clock that runs since the start of the host, with the identity of that start. No restart gives a
new hold time, and the date plays no part. After another start of the host, or if the point is missing or ahead, it is not known and counts as passed.

`resolves` names the critical event of the supervisor's record after which the service at the boundary was made. The monitor carries it on from file to file and never makes
one (`power_record`, which also has the format).

`interval` names the time since the last verified service, and with it the one critical battery that can be in it (`power_record`, INC5-F04-F). It is carried on like
`resolves`, also by a file that is found open and has lost its boundary. Where no trustworthy file is found the interval gets a new name: nobody can say that it is the former one.

What this cannot show: an older closed file put back in place of the current one; and a latch of a monitor that could never mark the file
because the storage failed from its start on (that monitor never reported an established history). The supervisor's own record of
FLT-PWR-CRITICAL is independent of it; both put back together are not recognized.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import threading
import time
import uuid
from pathlib import Path
from typing import Callable

from . import host_clock
from .battery_core import History
from .faults import NOT_MARKED
from .power_record import FILE, FORMAT, digest, parse
from .spaced import RETRY

NOT_CLOSED = "the previous battery monitor did not close its power history: what it latched last is not known, a critical battery included"
LATE = 1.0                                           # [s] a write that takes longer is reported
CLOSE = 2.0                                          # [s] an orderly end waits this long


class HistoryStore:
    def __init__(self, directory: str | Path, clock: Callable[[], float] = time.monotonic, since_start: Callable[[], float] = host_clock.since_start,
                 host_start: Callable[[], str] = host_clock.host_start):
        """clock: the one on which History.critical_since is given."""
        self.path = Path(directory) / FILE
        self.clock, self.since_start, self.host_start = clock, since_start, host_start

    def load(self) -> History:
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return self._unknown(f"no power history at {self.path}: earlier warnings are not known")
        except (OSError, UnicodeDecodeError) as exc:
            return self._unknown(f"power history unreadable: {type(exc).__name__}: {exc}")
        try:
            body = parse(text)
        except (ValueError, KeyError, TypeError) as exc:
            keep = self.path.with_name(f"{FILE}.unreadable-{hashlib.sha256(text.encode()).hexdigest()[:12]}")
            with contextlib.suppress(OSError):
                os.replace(self.path, keep)
            return self._unknown(f"power history not trusted ({exc}); kept as {keep.name}")
        critical, unfinished = body["critical"], body["open"]
        return History(body["boundary"], body["warning"], critical, NOT_CLOSED if unfinished and not critical else "",
                       critical and (body["shutdown"] or unfinished), self._local(body["critical_since"], body["host_start"]) if critical else None, body["resolves"], body["interval"])

    @staticmethod
    def _unknown(problem: str) -> History:
        return History(problem=problem, interval=f"no earlier record, {uuid.uuid4().hex}")

    def _local(self, since: float | None, host_start: str) -> float | None:
        return host_clock.from_record(since, host_start, self.clock(), self.since_start(), self.host_start())

    def body(self, h: History, in_use: bool = False) -> dict:
        """What the file says of a history. One that is not known is written without a boundary: it stays unknown."""
        return {"format": FORMAT, "boundary": h.boundary if h.established else "", "warning": h.warning, "critical": h.critical, "shutdown": h.shutdown,
                "open": in_use, "critical_since": host_clock.to_record(h.critical_since, self.clock(), self.since_start()), "host_start": self.host_start(), "resolves": h.resolves,
                "interval": h.named_interval}

    def save(self, h: History, in_use: bool = False) -> str:
        """'' or why it is not on record."""
        return self.write(self.body(h, in_use))

    def write(self, body: dict) -> str:
        tmp = self.path.with_name(f".{FILE}.{os.getpid()}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({**body, "sha256": digest(body)}, f, sort_keys=True, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            fd = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError as exc:
            with contextlib.suppress(OSError):
                tmp.unlink()
            return f"power history not written: {type(exc).__name__}: {exc}"
        return ""


class Recorder:
    """Keeps the file of a running monitor behind its history. One thread writes; the monitor publishes and never waits for it. Only the newest state is
    written, a failed write is repeated after RETRY, and a write that hangs is reported like one that failed."""

    def __init__(self, store: HistoryStore, history: History):
        self.store, self.history = store, history
        self._cv = threading.Condition()
        self._wanted: tuple | None = None            # (what must be on record, body)
        self._done: tuple | None = None              # what is
        self._since, self._failed, self._closing = 0.0, "", False
        threading.Thread(target=self._run, name="power-history", daemon=True).start()
        self.update()

    def update(self, close: bool = False) -> None:
        """The history may have changed."""
        with self._cv:
            self._closing |= close
            key = (*self.history.key(), self.history.established, not self._closing)
            if self._wanted is None or self._wanted[0] != key:
                self._wanted, self._since = (key, self.store.body(self.history, not self._closing)), time.monotonic()
                self._cv.notify_all()

    @property
    def problem(self) -> str:
        """Why the history cannot be relied on; ''. A change under way is none, until it is late; the mark at the start is one until it is there."""
        with self._cv:
            if self._wanted[0] == self._done:
                return ""
            if self._failed:
                return self._failed
            if self._done is None:
                return NOT_MARKED
            return f"power history not written within {LATE:g} s" if time.monotonic() - self._since > LATE else ""

    @property
    def failing(self) -> bool:
        with self._cv:
            return self._wanted[0] != self._done and (bool(self._failed) or time.monotonic() - self._since > LATE)

    def close(self, wait: float = CLOSE) -> str:
        """The orderly end: '' when the file is closed and complete. Otherwise it stays open, and the next monitor knows."""
        self.update(close=True)
        with self._cv:
            self._cv.wait_for(lambda: self._wanted[0] == self._done, wait)
        return self.problem or ("" if self._wanted[0] == self._done else "power history not closed in time")

    def _run(self) -> None:
        while True:
            with self._cv:
                self._cv.wait_for(lambda: self._wanted is not None and self._wanted[0] != self._done)
                key, body = self._wanted
            why = self.store.write(body)
            with self._cv:
                self._failed = why
                if not why:
                    self._done = key
                self._cv.notify_all()
                if why:                                      # a state that is new meanwhile waits as well: the disk is the same
                    end = time.monotonic() + RETRY
                    while (left := end - time.monotonic()) > 0 and not self._closing:
                        self._cv.wait(left)
                    if self._closing:
                        self._cv.wait(0.1)
