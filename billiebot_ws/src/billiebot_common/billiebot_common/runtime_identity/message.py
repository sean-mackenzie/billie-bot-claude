"""Conversion of the start-up identity artifact into billiebot_interfaces/RuntimeIdentity (IF-ROS-26).

The PQR evaluation is copied field by field from the resolver's `qualification` dictionary
(config.pqr.evaluate): its string states map one-to-one onto the QualificationStatus enumerations,
`manual_authorized` / `mission_authorized` are the EVALUATED results (not the record's declared
booleans), and `reasons` and `authorized_activities` are copied verbatim, never parsed. The full
evaluation, including qualification stage and mission scope, stays in the structured artifact.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from billiebot_interfaces.msg import (DataSource, IdentityElement, InterfaceVersion, QualificationStatus,
                                      RuntimeIdentity)
from builtin_interfaces.msg import Time

from ..config import pqr
from .collector import ELEMENTS

_ELEMENT = {"ESTABLISHED": IdentityElement.ESTABLISHED, "NOT_ESTABLISHED": IdentityElement.NOT_ESTABLISHED,
            "NOT_APPLICABLE": IdentityElement.NOT_APPLICABLE}
_SOURCE = {"PHYSICAL": DataSource.PHYSICAL, "SIMULATED": DataSource.SIMULATED, "MOCK": DataSource.MOCK,
           "REPLAY": DataSource.REPLAY}
_RECORD = {pqr.RECORD_NOT_ESTABLISHED: QualificationStatus.RECORD_NOT_ESTABLISHED,
           pqr.RECORD_INVALID: QualificationStatus.RECORD_INVALID, pqr.RECORD_VALID: QualificationStatus.RECORD_VALID}
_MATCH = {pqr.MATCH_NOT_EVALUATED: QualificationStatus.MATCH_NOT_EVALUATED,
          pqr.MATCH_MATCHED: QualificationStatus.MATCH_MATCHED,
          pqr.MATCH_MISMATCHED: QualificationStatus.MATCH_MISMATCHED,
          pqr.MATCH_NOT_ESTABLISHED: QualificationStatus.MATCH_NOT_ESTABLISHED}


def qualification_message(q: dict[str, Any]) -> QualificationStatus:
    m = QualificationStatus()
    m.record_status = _RECORD[q["record_status"]]
    m.version_known = q.get("record_version") is not None
    m.record_version = int(q["record_version"]) if m.version_known else 0
    m.record_sha256 = q.get("record_sha256") or ""
    m.firmware_match = _MATCH[q["firmware_match"]]
    m.configuration_match = _MATCH[q["configuration_match"]]
    m.manual_authorized = bool(q["manual_authorized"])
    m.mission_authorized = bool(q["mission_authorized"])
    m.authorized_activities = [str(a) for a in q.get("authorized_activities", [])]
    m.reasons = [str(r) for r in q.get("reasons", [])]
    return m


def to_message(artifact: dict[str, Any]) -> RuntimeIdentity:
    msg = RuntimeIdentity()
    t = dt.datetime.fromisoformat(artifact["startup_time"])
    ns = int(round(t.timestamp() * 1e9))
    msg.header.stamp = Time(sec=ns // 1_000_000_000, nanosec=ns % 1_000_000_000)
    msg.header.frame_id = ""
    msg.host = artifact["host"]
    msg.data_source = DataSource(value=_SOURCE[artifact["data_source"]])
    iv = artifact["interface_version"]
    msg.interface_version = InterfaceVersion(version=iv["version"], definitions_sha256=iv["definitions_sha256"])
    for name in ELEMENTS:
        e = artifact["elements"][name]
        setattr(msg, name, IdentityElement(status=_ELEMENT[e["status"]], value=e["value"], source=e["source"],
                                           detail=e["detail"]))
    msg.qualification = qualification_message(artifact["qualification"])
    return msg
