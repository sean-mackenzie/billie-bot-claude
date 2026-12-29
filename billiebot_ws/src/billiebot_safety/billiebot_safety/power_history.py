"""What the battery policy has latched, kept over restarts (SW §15.6 item 5, §15.7; V2-PWR-008; OD-INC5-03).

One JSON file with its own digest, replaced atomically. It belongs to a boundary: the power cycle or battery service since
which it is complete. Software cannot observe either on this hardware, so nothing in the operational software creates, changes or
removes a boundary: not a restart, not a recovered voltage, not a new session, clock or directory. A file that is missing or not
trustworthy therefore means "not known", never "nothing happened": the monitor then reports `history_established` false,
and no operational mode is authorized. The first boundary of a real robot needs a trustworthy indication and an owner
decision that do not exist yet.

What this cannot show: an older complete file put back in place of the current one. The supervisor's own record of
FLT-PWR-CRITICAL is independent of it; both put back together are not recognized.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from pathlib import Path

from .battery_core import History

FORMAT, FILE = "billiebot.power_history/1", "power_history.json"
KEYS = ("format", "boundary", "warning", "critical")


def _digest(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class HistoryStore:
    def __init__(self, directory: str | Path):
        self.path = Path(directory) / FILE

    def load(self) -> History:
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return History(problem=f"no power history at {self.path}: earlier warnings are not known")
        except (OSError, UnicodeDecodeError) as exc:
            return History(problem=f"power history unreadable: {type(exc).__name__}: {exc}")
        try:
            doc = json.loads(text)
            body = {k: doc[k] for k in KEYS}
            if doc["sha256"] != _digest(body) or body["format"] != FORMAT or not isinstance(body["boundary"], str) \
                    or not isinstance(body["warning"], bool) or not isinstance(body["critical"], bool):
                raise ValueError("digest, format or content mismatch")
        except (ValueError, KeyError, TypeError) as exc:
            keep = self.path.with_name(f"{FILE}.unreadable-{hashlib.sha256(text.encode()).hexdigest()[:12]}")
            with contextlib.suppress(OSError):
                os.replace(self.path, keep)
            return History(problem=f"power history not trusted ({exc}); kept as {keep.name}")
        return History(body["boundary"], body["warning"], body["critical"])

    def save(self, h: History) -> str:
        """'' or why it is not on record. A history that is not known is written without a boundary: it stays unknown."""
        body = {"format": FORMAT, "boundary": h.boundary if h.established else "", "warning": h.warning, "critical": h.critical}
        tmp = self.path.with_name(f".{FILE}.{os.getpid()}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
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
            return f"power history not written: {type(exc).__name__}: {exc}"
        return ""
