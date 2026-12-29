"""Physical qualification record (PQR): load, validate and evaluate (SW §23.9, §23.10, §26.4; V2-SAF-022, -023).

What this module decides, and what it does not. Five things are kept apart:

  1. declared permissions   what the owner wrote in `authorized_modes` (`declared_modes`)
  2. record validity        schema, illustrative flag, versioning, qualification stage and internal
                            consistency (a claim of satisfaction needs its evidence; a declared mode
                            must be one the stage permits; version 0 is stage v0)
  3. applicability          firmware applicability and motion-relevant configuration identity
                            against the running system, and the accepted-calibration record identity
  4. prerequisites          each physical qualification prerequisite that applies to the mode
                            (SW §23.9; HW §19.2, §19.4 DD-01; ICP §17.2), corroborated by the
                            effective configuration where its authoritative input exists
  5. authorization          the supervisor's complete decision (conditions C1 to C14 of SW §23.4):
                            NOT made here

Qualification stage (ICP §17.2, OD-01) is a field of its own, `qualification_stage`, and is not
derived from `identity.record_version`: versions increase monotonically with every accepted change
and a stage may hold several versions, so a new version of a v1 record is still v1. The stage bounds
the modes a record may declare (`STAGE_MODES`): v0 none (commissioning entries only), v1 MANUAL,
v2 and v3 MANUAL and MISSION. MISSION at v2 is for integrated verification only and at v3 is
restricted operational (`mission_scope`); the two are never reported as the same thing.

`manual_authorized` / `mission_authorized` (the QualificationStatus fields) are true only when the
record is valid, its stage permits the mode, it declares the mode, applies to the running system and
every applicable prerequisite is SATISFIED. That is condition C6 at the record level, nothing more. A prerequisite whose
authoritative input arrives in a later increment is NOT_EVALUATED, which never counts as satisfied.

A PQR problem never fails resolution: monitoring-only start-up, sensing and commissioning remain
possible. Commissioning activity authorizations (§23.10) are listed for any valid record, version 0
included, and do not depend on the operational prerequisites they exist to establish (V2-SAF-023);
their per-activity checks belong to the commissioning tooling (INC-5) and are reported NOT_EVALUATED.

`qualified_envelope` carries the record's numeric speed and acceleration limits to the nodes that clamp to them
(supervisor, arbiter, driver), and `map_ids` the maps in which it permits navigation. They are values of the
record, not a permission; None or an empty list means that nothing is qualified.

Software never writes or upgrades a PQR field; this module only reads.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

from . import strict_yaml
from .schema import Schema

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "pqr.schema.yaml"
FIRMWARE_SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "firmware_identity.schema.yaml"
DEFAULT_REL = "hardware/calibration/physical_qualification.yaml"

RECORD_NOT_ESTABLISHED, RECORD_INVALID, RECORD_VALID = "RECORD_NOT_ESTABLISHED", "RECORD_INVALID", "RECORD_VALID"
MATCH_NOT_EVALUATED, MATCH_MATCHED, MATCH_MISMATCHED, MATCH_NOT_ESTABLISHED = (
    "MATCH_NOT_EVALUATED", "MATCH_MATCHED", "MATCH_MISMATCHED", "MATCH_NOT_ESTABLISHED")
# Prerequisite states. Only SATISFIED counts towards a mode.
SATISFIED, NOT_SATISFIED, NOT_ESTABLISHED, MISMATCHED, NOT_EVALUATED = (
    "SATISFIED", "NOT_SATISFIED", "NOT_ESTABLISHED", "MISMATCHED", "NOT_EVALUATED")
MODES = ("manual", "mission")
OPERATIONAL = ("manual", "mission")
SCOPE = ("record-level physical qualification (condition C6, SW §23.9) only; not an operational authorization, "
         "which is the supervisor's decision under all conditions of SW §23.4")
ACTIVITY_CHECKS = ("NOT_EVALUATED: per-activity command set, envelope, restrictions and identity are checked by "
                   "the commissioning tooling (SW §23.10; INC-5)")
# Modes each qualification stage permits (ICP §17.2). v2 and v3 keep the MANUAL of v1, whose evidence
# they include; neither stage nor any other qualifies unrestricted autonomous operation.
STAGE_MODES = {"v0": (), "v1": ("manual",), "v2": ("manual", "mission"), "v3": ("manual", "mission")}
MISSION_NOT_PERMITTED, MISSION_INTEGRATED_VERIFICATION, MISSION_RESTRICTED_OPERATIONAL = (
    "NOT_PERMITTED", "INTEGRATED_VERIFICATION_ONLY", "RESTRICTED_OPERATIONAL")
MISSION_SCOPE = {"v0": MISSION_NOT_PERMITTED, "v1": MISSION_NOT_PERMITTED,
                 "v2": MISSION_INTEGRATED_VERIFICATION, "v3": MISSION_RESTRICTED_OPERATIONAL}
STAGE_RESTRICTION = {
    "v2": "PQR stage v2: MISSION for integrated verification only; not restricted operational release and not "
          "MV-01 (ICP §17.2)",
    "v3": "PQR stage v3: MISSION restricted operational for MV-01, within the recorded restrictions (ICP §17.2)",
}
UNRESTRICTED_AUTONOMY = ("unrestricted autonomous operation is not qualified by any record: `independent_stop` "
                         "covers the restricted, supervised envelope only (ICP OD-03, L-17; HW §19.4)")


def _fmw_match(doc_fw: dict[str, Any], running: dict[str, Any] | None, reasons: list[str]) -> str:
    """Administrative firmware match against the deployment record (SW §23.9)."""
    if running is None:
        reasons.append("running firmware identity not established (no deployment record given)")
        return MATCH_NOT_ESTABLISHED
    state = MATCH_MATCHED
    for unit in ("motor_nano", "sensor_nano"):
        if doc_fw[unit] is None:
            reasons.append(f"the record names no {unit} firmware identity")
            state = MATCH_MISMATCHED
        elif running.get(unit) is None:
            reasons.append(f"running {unit} firmware identity not established")
            if state == MATCH_MATCHED:
                state = MATCH_NOT_ESTABLISHED
        elif running[unit] != doc_fw[unit]:
            reasons.append(f"firmware applicability does not match the running {unit}")
            state = MATCH_MISMATCHED
    return state


def _consistency(doc: dict[str, Any]) -> list[str]:
    """Internal consistency: a claim of satisfaction without the basis it needs makes the record invalid."""
    errs: list[str] = []
    ident = doc["identity"]
    if doc["illustrative"]:
        errs.append("illustrative/template records cannot be used")
    if ident["supersedes"] is not None and ident["supersedes"] >= ident["record_version"]:
        errs.append("identity.supersedes must be lower than record_version")
    if ident["record_version"] == 0 and (doc["authorized_modes"]["manual"] or doc["authorized_modes"]["mission"]):
        errs.append("record version 0 authorizes no operational mode (SW §23.9)")
    stage = doc["qualification_stage"]
    if ident["record_version"] == 0 and stage != "v0":
        errs.append(f"record version 0 is the initial record and must be qualification stage v0, not {stage}")
    for m in MODES:
        if doc["authorized_modes"][m] and m not in STAGE_MODES[stage]:
            errs.append(f"qualification stage {stage} does not permit {m.upper()} "
                        f"(permits {[x.upper() for x in STAGE_MODES[stage]] or 'no operational mode'}; ICP §17.2)")
    signs = doc["motor_direction_encoder_sign"]
    if signs["left"]["qualified"] or signs["right"]["qualified"]:
        if signs["evidence"] is None:
            errs.append("motor_direction_encoder_sign: a qualified wheel needs the VO-06 evidence reference")
        if signs["harness_identity"] is None:
            errs.append("motor_direction_encoder_sign: a qualified wheel needs the harness identity (SW §23.9)")
    if doc["startup_reset_behaviour"]["established"] and doc["startup_reset_behaviour"]["evidence"] is None:
        errs.append("startup_reset_behaviour: established without an evidence reference")
    for k, p in doc["electrical_safety_prerequisites"].items():
        if p["satisfied"] and p["evidence"] is None:
            errs.append(f"electrical_safety_prerequisites.{k}: satisfied without an evidence reference")
    pw = doc["power_system_qualification"]
    if (pw["battery_calibration_accepted"] or pw["policy_thresholds_accepted"]) and pw["evidence"] is None:
        errs.append("power_system_qualification: accepted without an evidence reference")
    acts = doc["authorized_commissioning_activities"]
    if len(acts) != len(set(acts)):
        errs.append("authorized_commissioning_activities: an activity is listed twice")
    return errs


def _prereq(status: str, applies_to: tuple[str, ...], basis: str, reason: str = "") -> dict[str, Any]:
    d = {"status": status, "applies_to": list(applies_to), "basis": basis}
    if reason:
        d["reason"] = reason
    return d


def _claim(claimed: bool, corroboration: tuple[str, str] | None, what: str) -> tuple[str, str]:
    """Combine an owner claim in the record with its corroboration in the effective configuration."""
    if not claimed:
        return NOT_SATISFIED, f"the record does not state {what}"
    if corroboration is None or corroboration[0] == SATISFIED:
        return SATISFIED, ""
    return corroboration


def _envelope(env: dict[str, Any]) -> tuple[str, str]:
    if env["speed"] is None or env["acceleration"] is None:
        return NOT_ESTABLISHED, "the record states no qualified speed and acceleration envelope"
    vals = [env[g][c]["value"] for g in ("speed", "acceleration") for c in ("linear", "angular")]
    if not all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in vals):
        return NOT_SATISFIED, "the qualified operating envelope must be positive and finite in every component"
    return SATISFIED, ""


def _qualified_limits(env: dict[str, Any]) -> dict[str, float] | None:
    """The record's numeric limits, for the consumers that clamp to them; None unless every one is stated and valid."""
    if _envelope(env)[0] != SATISFIED:
        return None
    return {"linear": float(env["speed"]["linear"]["value"]), "angular": float(env["speed"]["angular"]["value"]),
            "linear_acceleration": float(env["acceleration"]["linear"]["value"]),
            "angular_acceleration": float(env["acceleration"]["angular"]["value"])}


def _status(record: str, **kw: Any) -> dict[str, Any]:
    out = {"scope": SCOPE, "record_status": record, "record_version": None, "record_sha256": None,
           "firmware_match": MATCH_NOT_EVALUATED, "configuration_match": MATCH_NOT_EVALUATED,
           "accepted_calibration_match": MATCH_NOT_EVALUATED, "qualification_stage": None,
           "mission_scope": MISSION_NOT_PERMITTED,
           "declared_modes": {m: None for m in MODES}, "prerequisites": {},
           "modes": {m: {"declared": None, "qualified": False, "unmet": ["record"]} for m in MODES},
           "manual_authorized": False, "mission_authorized": False, "qualified_envelope": None, "map_ids": [],
           "restrictions": [UNRESTRICTED_AUTONOMY],
           "authorized_activities": [], "activity_checks": ACTIVITY_CHECKS, "reasons": []}
    out.update(kw)
    return out


def load_firmware_identity(path: Path) -> dict[str, Any]:
    """The deployment record of the flashed firmware (VO-01): {motor_nano, sensor_nano}, each
    {source_commit, build} or null when not established. Raises ValueError when invalid."""
    doc = strict_yaml.load(Path(path), "firmware identity")
    errors = Schema.load(FIRMWARE_SCHEMA_PATH).validate(doc)
    if errors:
        raise ValueError("firmware identity invalid:\n  " + "\n  ".join(errors))
    return {k: doc[k] for k in ("motor_nano", "sensor_nano")}


def evaluate(pqr_file: Path | None, motion_relevant_sha256: str, active_motion_overrides: list[str],
             running_firmware: dict[str, Any] | None, *, accepted_calibration_sha256: str | None = None,
             calibration_gates: dict[str, dict[str, Any]] | None = None,
             policy_parameters: tuple[str, str] = (NOT_EVALUATED, "battery policy parameters not given")) -> dict[str, Any]:
    """Record-level qualification status of the PQR against the running system.

    running_firmware: {"motor_nano": {source_commit, build} | None, "sensor_nano": ...} from the
        deployment record, or None when the firmware identity is not established.
    accepted_calibration_sha256: digest of the accepted-calibration record in effect, None if none.
    calibration_gates: the resolver's per-function calibration gates (accepted values in effect).
    policy_parameters: (state, reason) of the battery policy thresholds P-PWR-05 to -08 in the
        effective configuration; NOT_EVALUATED while their owner does not exist.
    """
    gates = calibration_gates or {}
    if pqr_file is None:
        return _status(RECORD_NOT_ESTABLISHED, reasons=["no physical qualification record: no operational mode is qualified"])
    if not Path(pqr_file).is_file():
        return _status(RECORD_NOT_ESTABLISHED, reasons=["the named physical qualification record does not exist: "
                                                        "no operational mode is qualified"])
    raw = Path(pqr_file).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    try:
        doc = strict_yaml.loads(raw.decode("utf-8"), Path(pqr_file).name)
    except (ValueError, UnicodeDecodeError) as exc:
        return _status(RECORD_INVALID, record_sha256=sha, reasons=[str(exc)])
    errors = Schema.load(SCHEMA_PATH).validate(doc)
    if not errors:
        errors = _consistency(doc)
    if errors:
        return _status(RECORD_INVALID, record_sha256=sha, reasons=errors)

    version = doc["identity"]["record_version"]
    stage = doc["qualification_stage"]
    declared = {m: bool(doc["authorized_modes"][m]) for m in MODES}
    reasons: list[str] = []

    # ---- applicability to the running system
    fw = _fmw_match(doc["firmware_applicability"], running_firmware, reasons)
    rec_id = doc["configuration_identity"]["motion_relevant_sha256"]
    permitted = doc["calibration_status"]["override_permitted"]
    not_permitted = [p for p in active_motion_overrides if not permitted.get(p, False)]
    if rec_id is None:
        cfg = MATCH_NOT_ESTABLISHED
        reasons.append("the record names no motion-relevant configuration identity")
    elif rec_id != motion_relevant_sha256:
        cfg = MATCH_MISMATCHED
        reasons.append("motion-relevant configuration identity differs from the record")
    elif not_permitted:
        cfg = MATCH_MISMATCHED
        reasons.append(f"temporary overrides not permitted by the record: {sorted(not_permitted)}")
    else:
        cfg = MATCH_MATCHED
    rec_cal = doc["calibration_status"]["accepted_calibration_sha256"]
    if rec_cal is None:
        cal = MATCH_NOT_ESTABLISHED
    elif accepted_calibration_sha256 is None:
        cal = MATCH_MISMATCHED
    else:
        cal = MATCH_MATCHED if rec_cal == accepted_calibration_sha256 else MATCH_MISMATCHED

    def match_prereq(state: str, basis: str, what: str) -> dict[str, Any]:
        st = {MATCH_MATCHED: SATISFIED, MATCH_MISMATCHED: MISMATCHED}.get(state, NOT_ESTABLISHED)
        return _prereq(st, OPERATIONAL, basis, "" if st == SATISFIED else f"{what}: {state}")

    def gate(fid: str) -> tuple[str, str]:
        g = gates.get(fid)
        if g is None:
            return NOT_EVALUATED, f"calibration gate {fid} not evaluated"
        if g["satisfied"]:
            return SATISFIED, ""
        return NOT_SATISFIED, f"no accepted calibration in effect for {g['missing_accepted']} ({fid})"

    # ---- prerequisites (SW §23.9; HW §19.2, §19.4; ICP §17.2, L-10 to L-17)
    p: dict[str, dict[str, Any]] = {}
    p["firmware_applicability"] = match_prereq(fw, "SW §23.9 C6; VO-01; ICP L-7", "firmware applicability")
    p["configuration_identity"] = match_prereq(cfg, "SW §23.9 C6; V2-CFG-012", "motion-relevant configuration identity")
    if rec_cal is None:
        p["accepted_calibration_record"] = _prereq(NOT_ESTABLISHED, OPERATIONAL, "SW §23.9 calibration status",
                                                   "the record names no accepted-calibration record identity")
    elif accepted_calibration_sha256 is None:
        p["accepted_calibration_record"] = _prereq(NOT_SATISFIED, OPERATIONAL, "SW §23.9 calibration status",
                                                   "the record names an accepted-calibration record, but none is in effect")
    else:
        p["accepted_calibration_record"] = match_prereq(cal, "SW §23.9 calibration status", "accepted-calibration record")
    signs = doc["motor_direction_encoder_sign"]
    st, why = _claim(signs["left"]["qualified"] and signs["right"]["qualified"], gate("motor.closed_loop_nonzero"),
                     "VO-06 direction and encoder-sign qualification of both wheels")
    p["motor_direction_encoder_sign"] = _prereq(st, OPERATIONAL, "VO-06; V2-MOB-016; DD-01; ICP L-13", why)
    st, why = _claim(doc["startup_reset_behaviour"]["established"], None, "established start-up and reset behaviour")
    p["startup_reset_behaviour"] = _prereq(st, OPERATIONAL, "DD-01; HF-06; ICP L-11", why)
    elec = doc["electrical_safety_prerequisites"]
    for key, basis in (("isolation_method", "HW §19.4 DD-01 F1 (before powered motor commissioning); ICP L-10, L-10V"),
                       ("defined_startup_states", "HW §19.4 DD-01 F2 (before powered motor operation); ICP L-11"),
                       ("independent_stop", "ICP OD-03, L-17 F3 for the restricted, supervised envelope "
                                            "(any operational motion, PQR v1 and later)")):
        st, why = _claim(elec[key]["satisfied"], None, f"the electrical prerequisite {key} as satisfied")
        p[f"electrical.{key}"] = _prereq(st, OPERATIONAL, basis, why)
    pw = doc["power_system_qualification"]
    st, why = _claim(pw["battery_calibration_accepted"], gate("motion.operational"),
                     "an accepted battery measurement calibration")
    p["power.battery_calibration"] = _prereq(st, OPERATIONAL, "V2-PWR-013; C5; ICP L-16", why)
    st, why = _claim(pw["policy_thresholds_accepted"], policy_parameters, "accepted battery policy thresholds")
    p["power.policy_thresholds"] = _prereq(st, OPERATIONAL, "V2-PWR-013; P-PWR-05 to -08; ICP L-16", why)
    st, why = _envelope(doc["qualified_operating_envelope"])
    p["qualified_operating_envelope"] = _prereq(st, OPERATIONAL, "SW §23.9 envelope clamp (§23.4)", why)
    maps = doc["environmental_restrictions"]["map_ids"]
    p["environment.mission_area"] = _prereq(
        SATISFIED if maps else NOT_SATISFIED, ("mission",), "SW §23.9 environmental restrictions; ICP §17.2 v2, v3",
        "" if maps else "the record names no map in which navigation is permitted")

    modes: dict[str, dict[str, Any]] = {}
    for m in MODES:
        unmet = sorted(k for k, v in p.items() if m in v["applies_to"] and v["status"] != SATISFIED)
        if m not in STAGE_MODES[stage]:  # also refused by _consistency; kept as an independent gate
            unmet = ["qualification_stage"] + unmet
        if not declared[m]:
            unmet = ["declared_mode"] + unmet
        if version < 1:
            unmet = ["record_version"] + unmet
        modes[m] = {"declared": declared[m], "qualified": not unmet, "unmet": unmet}
    for k, v in p.items():
        if v["status"] != SATISFIED and any(declared[m] for m in v["applies_to"]):
            reasons.append(f"{k}: {v['status']}" + (f" ({v['reason']})" if v.get("reason") else ""))
    env = doc["environmental_restrictions"]
    restrictions = [UNRESTRICTED_AUTONOMY]
    if stage in STAGE_RESTRICTION:
        restrictions.append(STAGE_RESTRICTION[stage])
    if not env["billie_free_in_area"]:
        restrictions.append("Billie may not be free in the operating area (R-7)")
    if env["map_ids"]:
        restrictions.append(f"maps: {sorted(env['map_ids'])}")
    if env["floor_types"]:
        restrictions.append(f"floor types: {sorted(env['floor_types'])}")
    return _status(RECORD_VALID, record_version=version, record_sha256=sha, qualification_stage=stage,
                   mission_scope=MISSION_SCOPE[stage], firmware_match=fw, configuration_match=cfg,
                   accepted_calibration_match=cal, declared_modes=declared, prerequisites=p, modes=modes,
                   manual_authorized=modes["manual"]["qualified"], mission_authorized=modes["mission"]["qualified"],
                   qualified_envelope=_qualified_limits(doc["qualified_operating_envelope"]), map_ids=sorted(maps),
                   restrictions=restrictions, authorized_activities=list(doc["authorized_commissioning_activities"]),
                   reasons=reasons)
