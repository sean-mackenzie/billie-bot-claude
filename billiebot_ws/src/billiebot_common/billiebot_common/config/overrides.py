"""Detection of temporary-override expiry during operation (SW §26.5; V2-CFG-012).

Expiry at launch is handled by the resolver: the expired override is ignored with a warning and
the next layer is used. Expiry *during* operation never changes an effective value: this monitor
only reports which active overrides have expired and whether any of them is motion-relevant.

Enforcement is NOT implemented here and is deferred to the safety supervisor (later increment):
stop renewing the motion lease (`CND-CFG-EXPIRED`), end an active mission
`ABORTED_SYSTEM_FAILURE` ("configuration expired"), and keep motion inhibited until the
configuration is resolved again at a restart and motion is explicitly re-authorized.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

from .schema import parse_timestamp


@dataclass(frozen=True)
class ExpiredOverride:
    parameter: str
    expires_utc: str
    motion_relevant: bool


class OverrideExpiryMonitor:
    """Built from a resolved identity (identity.json). Holds a private copy of the override list."""

    def __init__(self, identity: dict[str, Any]):
        active = identity["host"]["override"].get("active", {})
        self._active = {pid: (parse_timestamp(rec["expires_utc"]), rec["expires_utc"], bool(rec["motion_relevant"]))
                        for pid, rec in active.items()}

    @property
    def parameters(self) -> list[str]:
        return sorted(self._active)

    def expired(self, now: dt.datetime) -> list[ExpiredOverride]:
        return [ExpiredOverride(pid, s, m) for pid, (t, s, m) in sorted(self._active.items()) if t <= now]

    def motion_relevant_expired(self, now: dt.datetime) -> bool:
        """True when the configuration in force is no longer valid for motion (V2-CFG-012)."""
        return any(e.motion_relevant for e in self.expired(now))

    def next_expiry(self) -> dt.datetime | None:
        return min((t for t, _, _ in self._active.values()), default=None)
