"""Latched faults and their local record (SW §23.7, V2-SAF-007, -010).

One JSON file, replaced atomically: written to a temporary file, flushed to the disk, renamed, directory flushed. It
carries its own digest. What cannot be read back is not trusted: the supervisor then starts with a latch of its own that says
so, and the unreadable file is kept beside it. A missing file means the same, because deleting it must not clear a fault:
the operator clears the resulting latch once (first start, new state directory).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

FORMAT = "billiebot.safety_latches/1"
FILE = "safety_latches.json"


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
        self.path = self.directory / FILE

    def load(self) -> tuple[State, str]:
        """(state, problem). A problem means that earlier latches may have been lost."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return State({}), f"no latch record at {self.path}"
        except (OSError, UnicodeDecodeError) as exc:
            return State({}), f"latch record unreadable: {type(exc).__name__}: {exc}"
        try:
            doc = json.loads(text)
            body = {k: doc[k] for k in ("format", "epoch", "latches", "base_events", "authority")}
            if doc["sha256"] != _digest(body) or body["format"] != FORMAT:
                raise ValueError("digest or format mismatch")
            latches = [Latch(**x) for x in body["latches"]]
            if not isinstance(body["epoch"], int) or not isinstance(body["authority"], bool) or not all(isinstance(x.code, str) and x.code for x in latches):
                raise ValueError("malformed content")
            return State({x.code: x for x in latches}, body["epoch"], body["base_events"], body["authority"]), ""
        except (ValueError, KeyError, TypeError) as exc:
            keep = self.path.with_name(f"{FILE}.unreadable-{hashlib.sha256(text.encode()).hexdigest()[:12]}")
            try:
                os.replace(self.path, keep)
            except OSError:
                pass
            return State({}), f"latch record not trusted ({exc}); kept as {keep.name}"

    def save(self, state: State) -> None:
        body = {"format": FORMAT, "epoch": state.epoch, "latches": [asdict(x) for _, x in sorted(state.latches.items())],
                "base_events": state.base_events, "authority": state.authority}
        tmp = self.path.with_name(f".{FILE}.{os.getpid()}.tmp")
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({**body, "sha256": _digest(body)}, f, sort_keys=True, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            fd = os.open(self.directory, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError as exc:
            with contextlib.suppress(OSError):
                tmp.unlink()
            raise StoreError(f"latch record not written: {type(exc).__name__}: {exc}") from None
