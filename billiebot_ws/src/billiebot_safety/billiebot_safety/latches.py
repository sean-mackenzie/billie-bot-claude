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

Trust boundary: the state directory, on the local disk of one host, written by this process only. NOT detected: record and witness put
back together (a restored disk image or directory); latches set since that copy are then lost without a sign, and cleared ones are back. The critical battery alone has another record (power_history). A witness that is lost
or unreadable leaves the recency open and is treated like a missing record.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

FORMAT = "billiebot.safety_latches/3"
FILE = "safety_latches.json"
WITNESS, WITNESS_FORMAT = "safety_latches.revision", "billiebot.safety_latches_revision/1"
KEYS = ("format", "revision", "epoch", "latches", "base_events", "authority", "removed", "authority_before")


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


class LatchStore:
    def __init__(self, directory: str | Path):
        if not str(directory):
            raise StoreError("no state directory given")
        self.directory = Path(directory)
        self.path, self.witness = self.directory / FILE, self.directory / WITNESS
        self._revision = 0                           # highest one that may be on the disk
        self._held: dict[str, Latch] = {}            # every latch in force since the last confirmed record, that one included
        self._authority = False                      # likewise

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
            body = {k: doc[k] for k in KEYS}
            if doc["sha256"] != _digest(body) or body["format"] != FORMAT:
                raise ValueError("digest or format mismatch")
            latches, removed = ([Latch(**x) for x in body[k]] for k in ("latches", "removed"))
            if not _count(body["revision"]) or not _count(body["epoch"]) or not all(isinstance(body[k], bool) for k in ("authority", "authority_before")) \
                    or not all(isinstance(x.code, str) and x.code for x in latches + removed):
                raise ValueError("malformed content")
        except (ValueError, KeyError, TypeError) as exc:
            return State({}), f"latch record not trusted ({exc}); kept as {self._keep(text)}"
        confirmed = body["revision"] == noted and not why
        state = State({x.code: x for x in (latches if confirmed else removed + latches)}, body["epoch"], body["base_events"],
                      body["authority"] or (body["authority_before"] and not confirmed))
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
                "authority_before": self._authority}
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
