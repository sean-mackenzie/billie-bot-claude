"""How far an orderly shutdown has come, kept over a restart of its coordinator (INC5-F04; V2-PWR-011). No ROS.

One JSON file with its own digest, replaced atomically, written by the coordinator only. For every step it says

    (absent)   its owner has not been asked
    asked      it was about to be asked, `attempts` times; whether the request arrived and what the owner did is not known. This proves no completion
    done       the owner confirmed it
    failed     it was refused, not answered in time, or skipped: over as well

The file never stands above the owner: what is only `asked` is asked again with the same identity (number of the shutdown and step), and the owner answers a step that it has
already done without doing it again. `earlier` holds the numbers of the shutdowns before this one, so that a late status about one of them begins nothing. The file of a former
shutdown is kept beside the new one under its number.

A thread of its own writes. The coordinator waits for it at most WRITE before it asks an owner: a disk that fails or hangs makes the record incomplete, which is reported, and
does not stop the shutdown.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Any

from .spaced import RETRY

FORMAT, FILE = "billiebot.shutdown_progress/1", "shutdown_progress.json"
ASKED, DONE, FAILED = "asked", "done", "failed"
STEPS = range(1, 6)                                      # ShutdownStep.STEP_*: flush, marker, notice, Pi, Jetson
KINDS = {"format": str, "request": int, "supervisor": str, "reason": str, "host_start": str, "steps": dict, "failures": list, "ended": bool, "earlier": list}


def _digest(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def parse(text: str) -> dict[str, Any]:
    """The verified body. ValueError, KeyError or TypeError: not trustworthy."""
    doc = json.loads(text)
    body = {k: doc[k] for k in KINDS}
    if doc["sha256"] != _digest(body) or body["format"] != FORMAT or not all(type(body[k]) is kind for k, kind in KINDS.items()):
        raise ValueError("digest, format or content mismatch")
    steps = body["steps"]
    if any(k not in map(str, STEPS) or x["state"] not in (ASKED, DONE, FAILED) or type(x["attempts"]) is not int for k, x in steps.items()) or body["request"] <= 0 \
            or not all(type(x) is int for x in body["earlier"]) or not all(type(x) is str for x in body["failures"]):
        raise ValueError("malformed content")
    if steps.get("2", {}).get("state") == DONE and steps.get("1", {}).get("state") != DONE:
        raise ValueError("a clean marker without a confirmed flush")
    return body


class Progress:
    def __init__(self, directory: str | Path):
        self.path = Path(directory) / FILE
        self._cv = threading.Condition()
        self._wanted: tuple[int, dict[str, Any]] | None = None
        self._done, self._problem = 0, ""
        threading.Thread(target=self._run, name="shutdown-progress", daemon=True).start()

    def load(self, wait: float) -> tuple[dict[str, Any] | None, str]:
        """(body, problem); None: there is none that can be used. A file that cannot be read in time counts as such."""
        got: list = []
        reader = threading.Thread(target=lambda: got.append(self._load()), name="shutdown-progress-load", daemon=True)
        reader.start()
        reader.join(wait)
        return got[0] if got else (None, f"the record of progress could not be read within {wait:g} s")

    def _load(self) -> tuple[dict[str, Any] | None, str]:
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None, ""
        except (OSError, UnicodeDecodeError) as exc:
            return None, f"record of progress unreadable: {type(exc).__name__}: {exc}"
        try:
            return parse(text), ""
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            keep = self.path.with_name(f"{FILE}.unreadable-{hashlib.sha256(text.encode()).hexdigest()[:12]}")
            with contextlib.suppress(OSError):
                os.replace(self.path, keep)
            return None, f"record of progress not trusted ({exc}); kept as {keep.name}"

    def offer(self, revision: int, body: dict[str, Any]) -> None:
        """Returns at once. Only the newest one is written."""
        with self._cv:
            if self._wanted is None or self._wanted[0] != revision:
                self._wanted = revision, body
                self._cv.notify_all()

    def state(self) -> tuple[int, str]:
        """(revision on the disk, why there is no newer one)."""
        with self._cv:
            return self._done, self._problem

    def _run(self) -> None:
        while True:
            with self._cv:
                self._cv.wait_for(lambda: self._wanted is not None and self._wanted[0] != self._done)
                revision, body = self._wanted
            why = self.write(body)
            with self._cv:
                self._problem = why
                if not why:
                    self._done = revision
            if why:
                time.sleep(RETRY)

    def write(self, body: dict[str, Any]) -> str:
        tmp = self.path.with_name(f".{FILE}.{os.getpid()}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with contextlib.suppress(FileNotFoundError, ValueError, KeyError, TypeError, AttributeError):
                if (former := parse(self.path.read_text(encoding="utf-8"))["request"]) != body["request"]:
                    shutil.copyfile(self.path, self.path.with_name(f"shutdown_progress.{former}.json"))
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({**body, "sha256": _digest(body)}, f, sort_keys=True, indent=1)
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
            return f"record of progress not written: {type(exc).__name__}: {exc}"
        return ""
