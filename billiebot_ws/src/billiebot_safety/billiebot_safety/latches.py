"""Latched faults and their local record (SW §23.7, V2-SAF-007, -010).

One JSON file, replaced atomically: written to a temporary file, flushed to the disk, renamed, directory flushed. It
carries its own digest. What cannot be read back is not trusted: the supervisor then starts with a latch of its own that says
so, and the unreadable file is kept beside it. A missing file means the same, because deleting it must not clear a fault:
the operator clears the resulting latch once (first start, new state directory).

A digest shows that a record is whole, not that it is the latest. Every record therefore has a revision, one higher than the last, and a
second file, the witness, holds the revision of the last record that was written completely. A record older than its witness was put
back and is not trusted. A newer one is right: the process ended between the two writes, or a write after the rename failed, and no
revision is used twice.

Trust boundary: the state directory, on the local disk of one host, written by this process only. NOT detected: record and witness put
back together (a restored disk image or directory). The critical battery alone has another record (power_history). A witness that is lost
or unreadable leaves the recency open and is treated like a missing record.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

FORMAT = "billiebot.safety_latches/2"
FILE = "safety_latches.json"
WITNESS, WITNESS_FORMAT = "safety_latches.revision", "billiebot.safety_latches_revision/1"
RETRY = 1.0                                         # [s] from the end of a failed write to the next attempt
KEYS = ("format", "revision", "epoch", "latches", "base_events", "authority")


@dataclass(frozen=True)
class Latch:
    code: str
    time_ns: int                                     # ROS (system) time the fault was raised
    reason: str
    detail: str                                      # triggering values


@dataclass
class State:
    latches: dict[str, Latch]
    epoch: int = 0                                   # last epoch used
    base_events: dict[str, Any] | None = None        # driver instance and the event counts already latched
    authority: bool = False                          # motion was authorized when this was written


class StoreError(RuntimeError):
    pass


def _digest(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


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


class LatchStore:
    def __init__(self, directory: str | Path):
        if not str(directory):
            raise StoreError("no state directory given")
        self.directory = Path(directory)
        self.path, self.witness = self.directory / FILE, self.directory / WITNESS
        self._revision = 0                           # highest one that may be on the disk

    def load(self) -> tuple[State, str]:
        """(state, problem). A problem means that earlier latches may have been lost."""
        noted, why = self._noted()
        self._revision = max(self._revision, noted)
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return State({}), f"no latch record at {self.path}"
        except (OSError, UnicodeDecodeError) as exc:
            return State({}), f"latch record unreadable: {type(exc).__name__}: {exc}"
        try:
            doc = json.loads(text)
            body = {k: doc[k] for k in KEYS}
            if doc["sha256"] != _digest(body) or body["format"] != FORMAT:
                raise ValueError("digest or format mismatch")
            latches = [Latch(**x) for x in body["latches"]]
            if not _count(body["revision"]) or not _count(body["epoch"]) or not isinstance(body["authority"], bool) \
                    or not all(isinstance(x.code, str) and x.code for x in latches):
                raise ValueError("malformed content")
        except (ValueError, KeyError, TypeError) as exc:
            return State({}), f"latch record not trusted ({exc}); kept as {self._keep(text)}"
        state = State({x.code: x for x in latches}, body["epoch"], body["base_events"], body["authority"])
        self._revision = max(self._revision, body["revision"])
        if body["revision"] < noted:                 # what it says did happen, so its latches stay; what is missing is not known
            return state, f"latch record rolled back: revision {body['revision']}, revision {noted} was written; a copy is {self._keep(text, copy=True)}"
        return state, f"latch record of unknown recency: {why}" if why else ""

    def _keep(self, text: str, copy: bool = False) -> str:
        keep = self.path.with_name(f"{FILE}.{'rolled-back' if copy else 'unreadable'}-{hashlib.sha256(text.encode()).hexdigest()[:12]}")
        with contextlib.suppress(OSError):
            keep.write_text(text, encoding="utf-8") if copy else os.replace(self.path, keep)
        return keep.name

    def _noted(self) -> tuple[int, str]:
        """(revision in the witness, why there is none)."""
        try:
            doc = json.loads(self.witness.read_text(encoding="utf-8"))
            if doc["format"] != WITNESS_FORMAT or doc["sha256"] != _digest({"revision": doc["revision"]}) or not _count(doc["revision"]):
                raise ValueError("digest or format mismatch")
            return doc["revision"], ""
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return 0, f"no trustworthy witness ({type(exc).__name__}: {exc})"

    def save(self, state: State) -> None:
        self._revision += 1                          # also when the write fails: it may have reached the disk
        body = {"format": FORMAT, "revision": self._revision, "epoch": state.epoch, "latches": [asdict(x) for _, x in sorted(state.latches.items())],
                "base_events": state.base_events, "authority": state.authority}
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            _replace(self.path, {**body, "sha256": _digest(body)})
            _replace(self.witness, {"format": WITNESS_FORMAT, "revision": self._revision, "sha256": _digest({"revision": self._revision})})
        except OSError as exc:
            raise StoreError(f"latch record not written: {type(exc).__name__}: {exc}") from None


def _count(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _replace(path: Path, doc: dict[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, sort_keys=True, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


class Inhibited:
    """The record of a supervisor that found no valid configuration (FLT-CFG): it authorizes nothing, keeps what was latched, and records
    its own fault and every stop, so that the next start with a valid configuration finds them. Without a record it says so."""

    def __init__(self, directory: str | Path, code: str, text: str, detail: str, wall_ns: int):
        self.state, self.problem, self.store = State({}), "", None
        try:
            self.store = LatchStore(directory)
            self.state, problem = self.store.load()
        except (StoreError, OSError) as exc:
            problem = str(exc)
        if problem:
            detail = f"{detail}; earlier latches are not known: {problem}"
        self.latch(code, text, detail, wall_ns)

    def latch(self, code: str, text: str, detail: str, wall_ns: int) -> None:
        self.state.latches.setdefault(code, Latch(code, wall_ns, text, detail[:500]))
        self.unsaved = True

    def save(self) -> bool:
        """After the publication of what it is about."""
        if not self.unsaved:
            return True
        if self.store is None:
            self.problem = "latch record not written: no state directory given"
            return False
        try:
            self.store.save(self.state)
            self.unsaved, self.problem = False, ""
        except StoreError as exc:
            self.problem = str(exc)
        return not self.unsaved
