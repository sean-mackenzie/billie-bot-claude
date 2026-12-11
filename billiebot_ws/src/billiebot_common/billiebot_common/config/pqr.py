"""Physical qualification record (PQR): load, validate and match (SW §23.9, §26.4; V2-SAF-022).

A PQR problem never fails resolution: the system still starts, senses and runs commissioning
activities. It only makes the operational modes unavailable. The status names follow
billiebot_interfaces/msg/QualificationStatus.

Software never writes or upgrades a PQR field; this module only reads.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from . import strict_yaml
from .schema import Schema

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "pqr.schema.yaml"
DEFAULT_REL = "hardware/calibration/physical_qualification.yaml"

RECORD_NOT_ESTABLISHED, RECORD_INVALID, RECORD_VALID = "RECORD_NOT_ESTABLISHED", "RECORD_INVALID", "RECORD_VALID"
MATCH_NOT_EVALUATED, MATCH_MATCHED, MATCH_MISMATCHED, MATCH_NOT_ESTABLISHED = (
    "MATCH_NOT_EVALUATED", "MATCH_MATCHED", "MATCH_MISMATCHED", "MATCH_NOT_ESTABLISHED")


def _status(record: str, **kw: Any) -> dict[str, Any]:
    out = {"record_status": record, "record_version": None, "record_sha256": None,
           "firmware_match": MATCH_NOT_EVALUATED, "configuration_match": MATCH_NOT_EVALUATED,
           "manual_authorized": False, "mission_authorized": False, "authorized_activities": [], "reasons": []}
    out.update(kw)
    return out


def evaluate(pqr_file: Path | None, motion_relevant_sha256: str, active_motion_overrides: list[str],
             running_firmware: dict[str, Any] | None) -> dict[str, Any]:
    """Status of the PQR against the running system.

    running_firmware: {"motor_nano": {source_commit, build}, "sensor_nano": {...}} from the
    deployment record, or None when the firmware identity is not established.
    """
    if pqr_file is None or not Path(pqr_file).exists():
        return _status(RECORD_NOT_ESTABLISHED, reasons=["no physical qualification record: no operational mode is authorized"])
    raw = Path(pqr_file).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    try:
        doc = strict_yaml.loads(raw.decode("utf-8"), Path(pqr_file).name)
    except (ValueError, UnicodeDecodeError) as exc:
        return _status(RECORD_INVALID, record_sha256=sha, reasons=[str(exc)])
    errors = Schema.load(SCHEMA_PATH).validate(doc)
    if not errors:
        ident = doc["identity"]
        if doc["illustrative"]:
            errors.append("illustrative/template records cannot be used")
        if ident["supersedes"] is not None and ident["supersedes"] >= ident["record_version"]:
            errors.append("identity.supersedes must be lower than record_version")
        if ident["record_version"] == 0 and (doc["authorized_modes"]["manual"] or doc["authorized_modes"]["mission"]):
            errors.append("record version 0 authorizes no operational mode (SW §23.9)")
    if errors:
        return _status(RECORD_INVALID, record_sha256=sha, reasons=errors)

    version = doc["identity"]["record_version"]
    reasons: list[str] = []
    # Firmware applicability (administrative match against the deployment record).
    if running_firmware is None:
        fw = MATCH_NOT_ESTABLISHED
        reasons.append("running firmware identity not established")
    else:
        fw = MATCH_MATCHED
        for unit in ("motor_nano", "sensor_nano"):
            if doc["firmware_applicability"][unit] is None or running_firmware.get(unit) != doc["firmware_applicability"][unit]:
                fw = MATCH_MISMATCHED
                reasons.append(f"firmware applicability does not match the running {unit}")
    # Motion-relevant configuration identity, allowing overrides the record permits.
    rec_id = doc["configuration_identity"]["motion_relevant_sha256"]
    permitted = doc["calibration_status"]["override_permitted"]
    not_permitted = [p for p in active_motion_overrides if not permitted.get(p, False)]
    if rec_id != motion_relevant_sha256:
        cfg = MATCH_MISMATCHED
        reasons.append("motion-relevant configuration identity differs from the record")
    elif not_permitted:
        cfg = MATCH_MISMATCHED
        reasons.append(f"temporary overrides not permitted by the record: {sorted(not_permitted)}")
    else:
        cfg = MATCH_MATCHED
    signs = doc["motor_direction_encoder_sign"]
    signs_ok = signs["left"]["qualified"] and signs["right"]["qualified"]
    power_ok = doc["power_system_qualification"]["battery_calibration_accepted"]
    matched = fw == MATCH_MATCHED and cfg == MATCH_MATCHED
    if not signs_ok:
        reasons.append("motor direction and encoder sign not qualified (VO-06)")
    if not power_ok:
        reasons.append("battery measurement calibration not accepted for operational motion")
    base = matched and signs_ok and power_ok
    return _status(RECORD_VALID, record_version=version, record_sha256=sha, firmware_match=fw, configuration_match=cfg,
                   manual_authorized=bool(base and doc["authorized_modes"]["manual"]),
                   mission_authorized=bool(base and doc["authorized_modes"]["mission"]),
                   authorized_activities=list(doc["authorized_commissioning_activities"]), reasons=reasons)
