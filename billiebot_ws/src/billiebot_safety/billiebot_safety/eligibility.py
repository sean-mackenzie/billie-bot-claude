"""Which modes the physical qualification record permits (C6, V2-SAF-022), from the verified snapshot. No ROS.

This is the only place where permission enters the supervisor. The evaluation itself is the resolver's (config/pqr.py);
nothing is decided a second time here. A snapshot of a non-physical process never carries physical permission
(driver_config.verified_snapshot refuses it), so with the repository configuration, and with every simulated, mock or
replayed source, no mode is eligible.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from billiebot_base.authorization import SOURCE_MANUAL, SOURCE_NAVIGATION, Envelope
from billiebot_base.driver_config import qualified_limits

MODE = {SOURCE_MANUAL: "manual", SOURCE_NAVIGATION: "mission"}


@dataclass(frozen=True)
class Eligibility:
    reasons: Mapping[int, tuple[str, ...]]           # per source; empty: eligible
    limits: Envelope | None                          # qualified numeric limits, None: none stated
    map_ids: tuple[str, ...] = ()
    basis: str = "physical qualification record"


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
    return Eligibility(reasons, qualified_limits(q), tuple(q.get("map_ids") or ()))
