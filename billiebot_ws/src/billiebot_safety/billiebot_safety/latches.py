"""Latched faults and their local record (SW §23.7, V2-SAF-007, -010).

One JSON file, replaced atomically: written to a temporary file, flushed to the disk, renamed, directory flushed. It
carries its own digest. What cannot be read back is not trusted: the supervisor then starts with a latch of its own that says
so, and the unreadable file is kept beside it. A missing file means the same, because deleting it must not clear a fault:
the operator clears the resulting latch once (first start, new state directory).

A digest shows that a record is whole, not that it is the latest. Every record therefore has a revision, one higher than the last, and a
second file, the witness, holds the revision of the last record that was written completely and thereby confirms it. No revision is used
twice. A record older than its witness was put back and is not trusted. One newer than its witness was never confirmed: the process ended
between the two writes, or a write after the rename failed and the caller was told so. What it adds holds, because it may have
happened. What it takes away does not: every record names the latches (`removed`) and the authority (`authority_before`) that were in force
since the last confirmed one and are not in it, and without its confirmation they are in force again. A clear therefore takes effect with
the rename of the witness and not before. If only the flush after that rename fails, the clear stands (`save` says so); a loss of power
may then bring the older witness and with it the latch back, never the reverse.

Beside the latches the record keeps what the shutdown after a critical battery needs (INC5-F04): since when the battery is critical, as a point on the clock
that runs since the start of the host, and the request for a shutdown, with its number. Both mean something only for the same start of the host. The number
is the identity of that shutdown (`power_record.request_number`); up to INC-5B2 it was a count, and one that is in force is kept as it is.
Format 5 adds two names to format 4 (INC5-F04-F): `critical_event`, that of the critical battery as the monitor gives it, from which the number of the request follows; and
`critical_over`, that of the last one with a verified service on record, so that an older file that turns up again does not begin it anew. A record of format 4 is read as it is:
its critical battery keeps the name it had there, that of the latch, and with it the number.

Trust boundary: the state directory, on the local disk of one host, written by this process only. NOT detected: record and witness put
back together (a restored disk image or directory); latches set since that copy are then lost without a sign, and cleared ones are back. The critical battery alone has another record (power_history). A witness that is lost
or unreadable leaves the recency open and is treated like a missing record.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import host_clock
from .power_record import Reading, event, request_number

FORMATS = {"billiebot.safety_latches/5": ("critical_event", "critical_over"), "billiebot.safety_latches/4": ()}          # what each adds to KEYS; the first one is written
FORMAT = next(iter(FORMATS))
BATTERY = "FLT-PWR-CRITICAL"
FILE = "safety_latches.json"
WITNESS, WITNESS_FORMAT = "safety_latches.revision", "billiebot.safety_latches_revision/1"
KEYS = ("format", "revision", "epoch", "latches", "base_events", "authority", "removed", "authority_before", "host_start", "critical_since", "critical_by_name",
        "shutdown_number", "shutdown_reason")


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
    critical_since: float | None = field(default=None, compare=False)        # of FLT-PWR-CRITICAL, on this host's monotonic clock; None: not known
    critical_by_name: bool = False                   # that latch rests on nothing but the word of a node that asked for a stop
    shutdown_number: int = 0                         # identity of the latest request
    shutdown_reason: str = ""                        # of a request made since the start of this host; '': there is none
    critical_event: str = ""                         # name of the critical battery the latest FLT-PWR-CRITICAL latch stands for; '': it has none but `battery_latch`
    critical_over: str = ""                          # `incident` of the latest one that a verified service came after

    def battery_latch(self) -> str:
        """The critical battery on record, by the name a service gives it; '' none. A latch that rests on a node's word alone has no battery behind it."""
        x = self.latches.get(BATTERY)
        return "" if x is None or self.critical_by_name else event(BATTERY, x.time_ns)

    def incident(self) -> str:
        """The same battery event by the name that outlasts this record."""
        return self.critical_event or self.battery_latch()

    def serviced(self) -> bool:
        return bool(self.battery_latch()) and self.critical_over == self.incident()

    def new_name(self, given: str) -> str:
        """For a new critical battery. One that comes after a service is another event whatever it is called: under the former name its shutdown would count as done."""
        return "" if given == self.critical_over else given

    def outlived(self, start: str) -> bool:
        """The shutdown on record was for a battery that has been serviced since, and another one is critical now: that one needs a shutdown of its own, also on the same start of the
        host. The former request is not withdrawn by this; its sequence comes to its end first (shutdown_core)."""
        return bool(self.critical_over and self.battery_latch()) and not self.serviced() and self.shutdown_number == request_number(self.critical_over, start)

    def superseded(self, r: Reading) -> bool:
        return bool(r.event) and r.event == self.critical_over


class StoreError(RuntimeError):
    pass


def _digest(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class LatchStore:
    def __init__(self, directory: str | Path):
        if not str(directory):
            raise StoreError("no state directory given")
        self.directory = Path(directory)
        self.path, self.witness = self.directory / FILE, self.directory / WITNESS
        self._revision = 0                           # highest one that may be on the disk
        self._held: dict[str, Latch] = {}            # every latch in force since the last confirmed record, that one included
        self._authority = False                      # likewise
        self.clock: Callable[[], float] = time.monotonic                     # the one on which State.critical_since is given
        self.since_start: Callable[[], float] = host_clock.since_start
        self.host_start: Callable[[], str] = host_clock.host_start

    def load(self) -> tuple[State, str]:
        """(state, problem). A problem means that earlier latches may have been lost."""
        state, problem = self._load()
        self._held, self._authority = dict(state.latches), state.authority
        return state, problem

    def _load(self) -> tuple[State, str]:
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
            body = {k: doc[k] for k in (*KEYS, *FORMATS.get(doc["format"], ()))}
            if doc["sha256"] != _digest(body) or body["format"] not in FORMATS:
                raise ValueError("digest or format mismatch")
            body = {"critical_event": "", "critical_over": "", **body}
            latches, removed = ([Latch(**x) for x in body[k]] for k in ("latches", "removed"))
            if not _count(body["revision"]) or not _count(body["epoch"]) or not all(isinstance(body[k], bool) for k in ("authority", "authority_before")) \
                    or not all(isinstance(x.code, str) and x.code for x in latches + removed) or not _count(body["shutdown_number"]) \
                    or not all(isinstance(body[k], str) for k in ("host_start", "shutdown_reason", "critical_event", "critical_over")) or not isinstance(body["critical_by_name"], bool) \
                    or not (body["critical_since"] is None or type(body["critical_since"]) in (int, float) and math.isfinite(body["critical_since"])):
                raise ValueError("malformed content")
        except (ValueError, KeyError, TypeError) as exc:
            return State({}), f"latch record not trusted ({exc}); kept as {self._keep(text)}"
        confirmed = body["revision"] == noted and not why
        state = State({x.code: x for x in (latches if confirmed else removed + latches)}, body["epoch"], body["base_events"],
                      body["authority"] or (body["authority_before"] and not confirmed))
        start = self.host_start()
        state.critical_since = host_clock.from_record(body["critical_since"], body["host_start"], self.clock(), self.since_start(), start)
        state.critical_by_name, state.shutdown_number = body["critical_by_name"], body["shutdown_number"]
        state.critical_event, state.critical_over = body["critical_event"], body["critical_over"]
        state.shutdown_reason = body["shutdown_reason"] if start and body["host_start"] == start else ""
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

    def save(self, state: State) -> str:
        """Returns when the record is confirmed, with what it could not make sure of. StoreError: it is not confirmed, and nothing that it takes away
        is gone."""
        self._revision += 1                          # also when the write fails: it may have reached the disk
        removed = [x for c, x in sorted(self._held.items()) if c not in state.latches]
        body = {"format": FORMAT, "revision": self._revision, "epoch": state.epoch, "latches": [asdict(x) for _, x in sorted(state.latches.items())],
                "base_events": state.base_events, "authority": state.authority, "removed": [asdict(x) for x in removed],
                "authority_before": self._authority, "host_start": self.host_start(),
                "critical_since": host_clock.to_record(state.critical_since, self.clock(), self.since_start()), "critical_by_name": state.critical_by_name,
                "shutdown_number": state.shutdown_number, "shutdown_reason": state.shutdown_reason,
                "critical_event": state.critical_event, "critical_over": state.critical_over}
        self._held, self._authority = {**self._held, **state.latches}, self._authority or state.authority
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            _replace(self.path, {**body, "sha256": _digest(body)})
            _flush(self.directory)
            _replace(self.witness, {"format": WITNESS_FORMAT, "revision": self._revision, "sha256": _digest({"revision": self._revision})})
        except OSError as exc:
            raise StoreError(f"latch record not written: {type(exc).__name__}: {exc}") from None
        self._held, self._authority = dict(state.latches), state.authority
        try:
            _flush(self.directory)
        except OSError as exc:
            return f"latch record written, but a loss of power may undo the latest clear: {type(exc).__name__}: {exc}"
        return ""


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
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def _flush(directory: Path) -> None:
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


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

    def critical_duty(self, r: Reading | None) -> None:
        """A critical battery on record ends in a shutdown here as well (OD-INC5B3-02). Without a configuration the hold time is not known, so it counts as over. r: the newest reading
        of the monitor's file, looked at again in every cycle. A request that is in force stays what it is."""
        s = self.state
        if r is not None and r.known:
            if (now := s.battery_latch()) and r.resolves == now and not s.serviced():
                s.critical_over, self.unsaved = s.incident(), True
            if r.critical and not s.superseded(r) and (not s.battery_latch() or s.serviced()):
                s.latches[BATTERY] = Latch(BATTERY, time.time_ns(), "battery state critical", "critical in the record of the battery monitor")
                s.critical_event, s.critical_since, s.critical_by_name, self.unsaved = s.new_name(r.event), r.critical_since, False, True
        if s.battery_latch() and not s.serviced() and self.store is not None and (not s.shutdown_reason or s.outlived(self.store.host_start())):
            s.shutdown_number = request_number(s.incident(), self.store.host_start() or f"unknown, {time.time_ns()}")
            s.shutdown_reason, self.unsaved = "battery critical on record; without a valid configuration no hold time is known", True

    def latch(self, code: str, text: str, detail: str, wall_ns: int) -> None:
        if code == BATTERY and code not in self.state.latches:        # it receives no battery status: a node has named the code
            self.state.critical_since, self.state.critical_by_name = None, True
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
