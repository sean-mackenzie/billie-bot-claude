"""Which modes the physical qualification record permits (C6, V2-SAF-022), from the verified snapshot. No ROS.

This is the only place where permission enters the supervisor. The evaluation itself is the resolver's (config/pqr.py);
nothing is decided a second time here. A snapshot of a non-physical process never carries physical permission
(driver_config.verified_snapshot refuses it), so with the repository configuration, and with every simulated, mock or
replayed source, no mode is eligible.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping

from billiebot_base.authorization import SOURCE_MANUAL, SOURCE_NAVIGATION, Envelope
from billiebot_base.driver_config import qualified_limits
from billiebot_common.config.schema import parse_timestamp

MODE = {SOURCE_MANUAL: "manual", SOURCE_NAVIGATION: "mission"}


@dataclass(frozen=True)
class Eligibility:
    reasons: Mapping[int, tuple[str, ...]]           # per source; empty: eligible
    limits: Envelope | None                          # qualified numeric limits, None: none stated
    map_ids: tuple[str, ...] = ()
    basis: str = "physical qualification record"
    accepted: float = -math.inf                      # [epoch s] acceptance of that record: before it no mode is eligible

    def problems(self, source: int, wall: float) -> tuple[str, ...]:
        """C6 at this wall-clock time. The resolver compared the acceptance with its own time; a clock set back since then is found here (INC5-F07)."""
        early = ("the clock is before the acceptance of the physical qualification record",) if not wall >= self.accepted else ()
        return tuple(self.reasons.get(source, ("source not evaluated",))) + early


def evaluate(snapshot: Mapping[str, Any], data_source: str) -> Eligibility:
    q = snapshot["status"]["qualification"]
    reasons = {}
    for source, mode in MODE.items():
        out = []
        if data_source != "PHYSICAL":
            out.append(f"a {data_source} process has no physical operational authorization")
        if q[f"{mode}_authorized"] is not True:
            unmet = (q["modes"].get(mode) or {}).get("unmet") or []
            out.append(f"{mode} is not authorized by the physical qualification record ({q['record_status']}; unmet: "
                       f"{', '.join(map(str, unmet)) or 'none stated'})")
        if qualified_limits(q) is None:
            out.append("no qualified operating envelope")
        reasons[source] = tuple(out)
    accepted = q.get("accepted_utc")
    return Eligibility(reasons, qualified_limits(q), tuple(q.get("map_ids") or ()), accepted=parse_timestamp(accepted).timestamp() if accepted else -math.inf)
