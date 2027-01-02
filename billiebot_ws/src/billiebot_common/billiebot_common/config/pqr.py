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

A PQR problem never fails resolution: monitoring-only start-up and sensing remain possible.

Acceptance and supersession (#91). `accepted_by` in a record is a name; it proves nothing. What shows acceptance is the entry of
the acceptance history beside the record, which ties the record's bytes to the owner's decision, and the record in use must be the
last entry. Without a history nothing is authorized, commissioning included. Not recognized: record and history put back
together. There is no network access.

Commissioning entries (SW §23.10; ICP §12.1). Each entry of an accepted record, version 0 included, is evaluated for itself against its own
applicability (`activities`): it does not depend on the operational prerequisites it exists to establish (V2-SAF-023), with one
exception that no entry can waive: a non-zero `m` needs the accepted VO-06 with internal negative feedback (L-13, H-4).
`authorized_activities` lists those in force. An entry in force is not permission to start: commissioning.py also asks for the owner's activity
authorization record of the session (AAR), and checks every command. No entry grants an operational mode.

`qualified_envelope` carries the record's numeric speed and acceleration limits to the nodes that clamp to them
(supervisor, arbiter, driver), and `map_ids` the maps in which it permits navigation. They are values of the
record, not a permission; None or an empty list means that nothing is qualified.

Software never writes or upgrades a PQR field; this module only reads.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import math
from pathlib import Path
from typing import Any

from . import strict_yaml
from .schema import Schema, parse_timestamp

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "pqr.schema.yaml"
HISTORY_SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "pqr_history.schema.yaml"
FIRMWARE_SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "firmware_identity.schema.yaml"
DEFAULT_REL = "hardware/calibration/physical_qualification.yaml"

RECORD_NOT_ESTABLISHED, RECORD_INVALID, RECORD_VALID = "RECORD_NOT_ESTABLISHED", "RECORD_INVALID", "RECORD_VALID"
MATCH_NOT_EVALUATED, MATCH_MATCHED, MATCH_MISMATCHED, MATCH_NOT_ESTABLISHED = (
    "MATCH_NOT_EVALUATED", "MATCH_MATCHED", "MATCH_MISMATCHED", "MATCH_NOT_ESTABLISHED")
# Prerequisite states. Only SATISFIED counts towards a mode.
SATISFIED, NOT_SATISFIED, NOT_ESTABLISHED, MISMATCHED, NOT_EVALUATED = (
    "SATISFIED", "NOT_SATISFIED", "NOT_ESTABLISHED", "MISMATCHED", "NOT_EVALUATED")
MODES = ("manual", "mission")
ELECTRICAL = ("isolation_method", "defined_startup_states", "independent_stop", "restart_prevention")
OPERATIONAL = ("manual", "mission")
SCOPE = ("record-level physical qualification (condition C6, SW §23.9) only; not an operational authorization, "
         "which is the supervisor's decision under all conditions of SW §23.4")
SUPERSESSION_NOT_EVALUATED, SUPERSESSION_CONSISTENT, SUPERSESSION_VIOLATED, SUPERSESSION_NOT_ESTABLISHED = (
    "SUPERSESSION_NOT_EVALUATED", "SUPERSESSION_CONSISTENT", "SUPERSESSION_VIOLATED", "SUPERSESSION_NOT_ESTABLISHED")
# Firmware commands an entry may list per activity, at most (ICP §12.1, CB-2 to CB-10). An activity that is not here has no entry.
# m: Z = zero only, N = also non-zero.
_BASIC = {"b": "", "e": "", "r": ""}
ACTIVITY_COMMANDS: dict[str, dict[str, str]] = {
    "CB-2": _BASIC, "CB-3": {}, "CB-4": {}, "CB-5": {**_BASIC, "o": "N", "m": "Z"}, "CB-6": {**_BASIC, "o": "N", "m": "N", "u": ""},
    "CB-7": {**_BASIC, "m": "N", "u": ""}, "CB-8": {}, "CB-9": {}, "CB-10": {}}
COMMAND_DEVICE = "motor_nano"                             # the device of every command an entry can list; the Sensor Nano takes none
# Rows of the prerequisite ladder (ICP §12.2) that the entry must state and the session's authorization record confirms, at least. Rows that
# depend on the supply or the wiring used (L-3, L-4a, L-5, L-5S, L-14b) are the procedure's; software knows neither. L-11 is verified in the first steps of
# CB-5 itself. Listing a row satisfies no DD-01 prerequisite.
_SAFE = ("L-1", "L-6")
_BRIDGE = ("L-1", "L-2", "L-7", "L-10", "L-12", "L-14a")
ACTIVITY_PRECONDITIONS: dict[str, tuple[str, ...]] = {
    "CB-2": _SAFE, "CB-3": _SAFE, "CB-4": (*_SAFE, "L-4b", "L-8"), "CB-5": _BRIDGE, "CB-6": (*_BRIDGE, "L-10V", "L-11", "L-13"),
    "CB-7": (*_BRIDGE, "L-10V", "L-11", "L-13", "L-14c", "L-15"), "CB-8": _SAFE, "CB-9": _SAFE, "CB-10": _SAFE}
# Entry evidence per stage (ICP §17.2), each stage with that of the stages before it. H-7F is needed for the floor.
_V1 = ("L-7", "L-7S", "VO-02", "VO-03", "VO-04", "VO-05", "VO-06", "VO-07", "VO-09", "VO-10", "VO-14", "VO-15", "VO-16", "VO-17", "VO-18", "VO-19",
       "VO-22", "VO-23", "VO-24", "F1", "F2", "RP", "F3", "SC-02", "SC-03", "SC-04", "WHEEL-GEOMETRY", "D2", "CC-1", "H-7")
_V2 = (*_V1, "H-7F", "CC-2", "SC-05", "SC-06-PRELIMINARY", "MAP-ROUTES", "E3-NAVIGATION", "CB-7-STOPPING", "H-8")
STAGE_EVIDENCE = {"v0": (), "v1": _V1, "v2": _V2,
                  "v3": (*_V2, "CC-3", "CC-4", "ISSUE-80", "ISSUE-81", "ISSUE-99", "SC-01", "SC-06", "P-NAV-03", "VO-21", "ICP-17-8", "D3", "H-9")}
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
    for w in ("left", "right"):
        if signs[w]["qualified"] and not {signs[w]["motor_sign"], signs[w]["encoder_sign"]} <= {1, -1}:
            errs.append(f"motor_direction_encoder_sign.{w}: a qualified wheel needs its motor and encoder sign, +1 or -1")
        fb = signs[w]["internal_negative_feedback"]
        if fb["satisfied"] and fb["evidence"] is None:
            errs.append(f"motor_direction_encoder_sign.{w}.internal_negative_feedback: satisfied without an evidence reference")
    if signs["harness_identity"] is not None and signs["harness_identity"] != doc["hardware_applicability"]["harness_identity"]:
        errs.append("motor_direction_encoder_sign.harness_identity is not the harness the record applies to")
    if signs["left"]["qualified"] or signs["right"]["qualified"]:
        if signs["evidence"] is None:
            errs.append("motor_direction_encoder_sign: a qualified wheel needs the VO-06 evidence reference")
        if signs["harness_identity"] is None:
            errs.append("motor_direction_encoder_sign: a qualified wheel needs the harness identity (SW §23.9)")
    if doc["startup_reset_behaviour"]["established"] and doc["startup_reset_behaviour"]["evidence"] is None:
        errs.append("startup_reset_behaviour: established without an evidence reference")
    elec = doc["electrical_safety_prerequisites"]
    for k in ELECTRICAL:
        p = elec[k]
        if p["satisfied"] and p["evidence"] is None:
            errs.append(f"electrical_safety_prerequisites.{k}: satisfied without an evidence reference")
    pw = doc["power_system_qualification"]
    if (pw["battery_calibration_accepted"] or pw["policy_thresholds_accepted"]) and pw["evidence"] is None:
        errs.append("power_system_qualification: accepted without an evidence reference")
    env = doc["environmental_restrictions"]
    if env["billie_free_in_area"]:
        errs.append("environmental_restrictions: no stage permits Billie to be free in the operating area (ICP §17.2; R-7)")
    modes = doc["authorized_modes"]
    if modes["mission"] and "FLOOR" not in env["surfaces"]:
        errs.append("MISSION is declared, but the record does not permit the floor")
    acts = [a["activity"] for a in doc["authorized_commissioning_activities"]]
    if len(acts) != len(set(acts)):
        errs.append("authorized_commissioning_activities: an activity is listed twice")
    for a in doc["authorized_commissioning_activities"]:
        errs += [f"authorized_commissioning_activities.{a['activity']}: {e}" for e in _entry_errors(a)]
    return errs


def _entry_errors(a: dict[str, Any]) -> list[str]:
    """What no entry may state (ICP §12.1), whoever accepts it."""
    allowed = ACTIVITY_COMMANDS.get(a["activity"])
    if allowed is None:
        return ["not a commissioning activity that has an entry (CB-2 to CB-10)"]
    errs, seen = [], set()
    for c in a["commands"]:
        name, target = c["command"], c["target"]
        if name in seen:
            errs.append(f"command {name} is listed twice")
        seen.add(name)
        if name not in allowed:
            errs.append(f"command {name} is not permitted in this activity (at most {sorted(allowed) or 'none'})")
            continue
        if name not in ("m", "o"):
            if target != "NONE" or c["max_magnitude"] is not None or c["max_burst"] is not None:
                errs.append(f"command {name} has no output: target NONE, no magnitude, no burst")
        elif target == "NONE":
            errs.append(f"command {name}: ZERO_ONLY or NONZERO must be stated")
        elif target == "NONZERO" and allowed[name] == "Z":
            errs.append(f"non-zero {name} is not permitted in this activity")
        elif (target == "NONZERO") != (c["max_magnitude"] is not None and c["max_burst"] is not None):
            errs.append(f"command {name}: a non-zero target needs its magnitude and burst limit, and zero has none")
        if (name == "u") != bool(c.get("arguments")):
            errs.append("the exact arguments are stated for u, and only for u")
    moves = any(c["target"] == "NONZERO" for c in a["commands"])
    if a["commands"] and COMMAND_DEVICE not in a["devices"]:
        errs.append(f"commands are listed without their device {COMMAND_DEVICE}")
    if moves and ({a["applicability"][k] for k in ("harness_identity", "dd01_identity")} & {None} or a["applicability"]["motor_nano"] is None):
        errs.append("a commanded motor needs the firmware, harness and DD-01 identity it applies to")
    if "m" in allowed and "m" not in seen:
        errs.append("m is not listed: the tool could not establish a safe controller state with m 0 0 (ICP §12.1)")
    lacking = [r for r in ACTIVITY_PRECONDITIONS[a["activity"]] if r not in a["preconditions"]]
    if lacking:
        errs.append(f"prerequisites {lacking} are not stated (ICP §12.2)")
    v = a["validity"]
    if v["not_after"] is not None and parse_timestamp(v["not_after"]) <= parse_timestamp(v["not_before"]):
        errs.append("validity ends before it begins")
    return errs


def history_path(record: Path | str) -> Path:
    """<directory>/<record name>.history.yaml"""
    p = Path(record)
    return p.with_name(f"{p.stem}.history.yaml")


def _supersession(record: Path, sha: str, ident: dict[str, Any], now: dt.datetime | None) -> tuple[str, str, dict[str, Any] | None]:
    """(state, why not consistent, the history entry that accepted this record). `now`: the time of the evaluation. An acceptance counts from
    its instant on, whatever time zone it is written in. One that lies ahead, of this or of an earlier version, shows that the clock or the history
    is wrong; which of them software cannot tell, and neither then proves an acceptance. The same holds when the time is not known."""
    path = history_path(record)
    if not path.is_file():
        return SUPERSESSION_NOT_ESTABLISHED, f"no acceptance history ({path.name}): neither acceptance nor the prior record is shown", None
    try:
        doc = strict_yaml.load(path, path.name)
        errs = Schema.load(HISTORY_SCHEMA_PATH).validate(doc)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        errs = [str(exc)]
    if errs:
        return SUPERSESSION_NOT_ESTABLISHED, f"acceptance history not usable: {'; '.join(errs[:3])}", None
    seen = doc["records"]
    if seen[0]["record_version"] != 0 or seen[0]["supersedes"] is not None:
        return SUPERSESSION_NOT_ESTABLISHED, "the acceptance history does not begin with version 0", None
    for a, b in zip(seen, seen[1:]):
        if b["record_version"] <= a["record_version"] or b["supersedes"] != a["record_version"] or parse_timestamp(b["accepted_utc"]) < parse_timestamp(a["accepted_utc"]):
            return SUPERSESSION_VIOLATED, f"the acceptance history is not a sequence at version {b['record_version']}", None
    if now is None or now.tzinfo is None:
        return SUPERSESSION_NOT_ESTABLISHED, "the time of this evaluation is not known: no acceptance can be judged", None
    ahead = [("the record is dated", ident["date"])] + [(f"version {e['record_version']} is recorded as accepted at", e["accepted_utc"]) for e in seen]
    for what, stamp in ahead:
        if parse_timestamp(stamp) > now:
            return SUPERSESSION_NOT_ESTABLISHED, f"{what} {stamp}, after the time of this evaluation: the clock or the date is wrong", None
    last, version = seen[-1], ident["record_version"]
    entry = next((e for e in seen if e["record_version"] == version), None)
    if entry is not None and entry["record_sha256"] != sha:
        return SUPERSESSION_VIOLATED, f"version {version} was accepted with other content", None
    if version < last["record_version"]:
        return SUPERSESSION_VIOLATED, f"record version {version} was superseded by {last['record_version']}", None
    if entry is None:
        return SUPERSESSION_NOT_ESTABLISHED, f"version {version} has no entry in the acceptance history: not accepted", None
    if ident["supersedes"] != entry["supersedes"]:
        return SUPERSESSION_VIOLATED, f"the record supersedes {ident['supersedes']}, the version accepted before it is {entry['supersedes']}", None
    if ident["accepted_by"] != entry["accepted_by"]:
        return SUPERSESSION_VIOLATED, "the record and its acceptance name different people", None
    if parse_timestamp(entry["accepted_utc"]) < parse_timestamp(ident["date"]):
        return SUPERSESSION_VIOLATED, f"the record is dated {ident['date']}, after its acceptance at {entry['accepted_utc']}", None
    return SUPERSESSION_CONSISTENT, "", entry


def _latest(*dates: str | None) -> str | None:
    known = [parse_timestamp(d) for d in dates if d is not None]
    return max(known).isoformat() if known else None


def _nonzero_m(a: dict[str, Any]) -> bool:
    return any(c["command"] == "m" and c["target"] == "NONZERO" for c in a["commands"])


def _activity(a: dict[str, Any], motion_sha: str, firmware: dict[str, Any] | None, hardware: dict[str, Any] | None, nonzero_m: list[str],
              valid_from: str | None) -> dict[str, Any]:
    """An accepted entry against the running system. Its dates, the session and every command are checked when it is used (commissioning.py)."""
    why, ap = [], a["applicability"]
    for unit in ("motor_nano", "sensor_nano"):
        if ap[unit] is not None and (firmware or {}).get(unit) != ap[unit]:
            why.append(f"{unit} firmware is not established as the one the entry applies to")
    for key in ("harness_identity", "dd01_identity"):
        if ap[key] is not None and (hardware or {}).get(key) != ap[key]:
            why.append(f"{key} is not established as the one the entry applies to")
    if ap["motion_relevant_sha256"] is not None and ap["motion_relevant_sha256"] != motion_sha:
        why.append("the motion-relevant configuration is not the one the entry applies to")
    if _nonzero_m(a):
        why += [f"non-zero m: {x}" for x in nonzero_m]
    dates = {k: None if v is None else parse_timestamp(v).isoformat() for k, v in a["validity"].items()}
    return {**{k: v for k, v in a.items() if k != "validity"}, "validity": dates, "valid_from_utc": valid_from, "in_force": not why, "reasons": why}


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
           "supersession": SUPERSESSION_NOT_EVALUATED, "acceptance_decision": None, "accepted_utc": None, "hardware_match": MATCH_NOT_EVALUATED,
           "firmware_match": MATCH_NOT_EVALUATED, "configuration_match": MATCH_NOT_EVALUATED,
           "accepted_calibration_match": MATCH_NOT_EVALUATED, "qualification_stage": None,
           "mission_scope": MISSION_NOT_PERMITTED,
           "declared_modes": {m: None for m in MODES}, "prerequisites": {},
           "modes": {m: {"declared": None, "qualified": False, "unmet": ["record"]} for m in MODES},
           "mode_valid_from_utc": {m: None for m in MODES},
           "manual_authorized": False, "mission_authorized": False, "qualified_envelope": None, "map_ids": [],
           "restrictions": [UNRESTRICTED_AUTONOMY],
           "authorized_activities": [], "activities": [], "reasons": []}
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


def load_hardware_identity(path: Path) -> dict[str, Any] | None:
    """The hardware part of the same deployment record: {harness_identity, dd01_identity}, or None when not stated."""
    doc = strict_yaml.load(Path(path), "firmware identity")
    return doc.get("hardware") if isinstance(doc, dict) else None


def _hw_match(rec: dict[str, Any], running: dict[str, Any] | None, reasons: list[str]) -> str:
    state = MATCH_MATCHED
    for key, what in (("harness_identity", "harness"), ("dd01_identity", "DD-01 arrangement")):
        if rec[key] is None:
            reasons.append(f"the record names no {what}")
            state = MATCH_MISMATCHED
        elif (running or {}).get(key) is None:
            reasons.append(f"installed {what} not established (deployment record)")
            state = MATCH_NOT_ESTABLISHED if state == MATCH_MATCHED else state
        elif running[key] != rec[key]:
            reasons.append(f"the installed {what} is not the one the record applies to")
            state = MATCH_MISMATCHED
    return state


def evaluate(pqr_file: Path | None, motion_relevant_sha256: str, active_motion_overrides: list[str],
             running_firmware: dict[str, Any] | None, *, accepted_calibration_sha256: str | None = None,
             calibration_gates: dict[str, dict[str, Any]] | None = None,
             policy_parameters: tuple[str, str] = (NOT_EVALUATED, "battery policy parameters not given"),
             running_hardware: dict[str, Any] | None = None,
             effective_signs: tuple[Any, Any] = (None, None), now: dt.datetime | None = None,
             calibration_accepted_utc: str | None = None, overrides_created_utc: str | None = None) -> dict[str, Any]:
    """Record-level qualification status of the PQR against the running system.

    running_firmware: {"motor_nano": {source_commit, build} | None, "sensor_nano": ...} from the
        deployment record, or None when the firmware identity is not established.
    accepted_calibration_sha256: digest of the accepted-calibration record in effect, None if none.
    calibration_gates: the resolver's per-function calibration gates (accepted values in effect).
    policy_parameters: (state, reason) of the battery policy thresholds P-PWR-05 to -08 in the
        effective configuration.
    running_hardware: {harness_identity, dd01_identity} from the deployment record, or None.
    effective_signs: (motor signs, encoder signs) in effect, each (left, right).
    now: the one time all dates are compared with, timezone-aware. None: not known, and then no acceptance is established.
    calibration_accepted_utc: latest acceptance of an accepted-calibration value in effect.
    overrides_created_utc: latest creation of a temporary override; before it the resolver refuses the override itself.

    Every permission carries the time from which its evidence is valid (`mode_valid_from_utc`, and `valid_from_utc` of each activity; INC5-F07). A process that uses
    the snapshot later compares it with its own clock, so that a clock set back finds the same as a new evaluation would. The calibration counts
    where the permission needs it: for the modes, and for an activity with non-zero `m`.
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

    # ---- acceptance, then applicability to the running system
    order, why_not, accepted = _supersession(Path(pqr_file), sha, doc["identity"], now)
    if order != SUPERSESSION_CONSISTENT:
        reasons.append(why_not)
    hw = _hw_match(doc["hardware_applicability"], running_hardware, reasons)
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
    cal_ahead = calibration_accepted_utc is not None and (now is None or now.tzinfo is None or parse_timestamp(calibration_accepted_utc) > now)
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
    st = {SUPERSESSION_CONSISTENT: SATISFIED, SUPERSESSION_VIOLATED: NOT_SATISFIED}.get(order, NOT_ESTABLISHED)
    p["owner_acceptance"] = _prereq(st, OPERATIONAL, "SW §23.9 identity; ICP §12.1 event 7", why_not)
    p["hardware_applicability"] = match_prereq(hw, "SW §23.9; HW §19.4 DD-01; ICP L-10, L-13", "harness and DD-01 arrangement")
    lacking = [e for e in STAGE_EVIDENCE[stage] if e not in doc["stage_evidence"]]
    floor = "FLOOR" in doc["environmental_restrictions"]["surfaces"]
    if floor and stage != "v0" and "H-7F" not in doc["stage_evidence"] and "H-7F" not in lacking:
        lacking.append("H-7F")
    p["stage_evidence"] = _prereq(NOT_ESTABLISHED if lacking else SATISFIED, OPERATIONAL, "ICP §17.2",
                                  f"no evidence reference for {lacking}" if lacking else "")
    p["firmware_applicability"] = match_prereq(fw, "SW §23.9 C6; VO-01; ICP L-7", "firmware applicability")
    p["configuration_identity"] = match_prereq(cfg, "SW §23.9 C6; V2-CFG-012", "motion-relevant configuration identity")
    if rec_cal is None:
        p["accepted_calibration_record"] = _prereq(NOT_ESTABLISHED, OPERATIONAL, "SW §23.9 calibration status",
                                                   "the record names no accepted-calibration record identity")
    elif accepted_calibration_sha256 is None:
        p["accepted_calibration_record"] = _prereq(NOT_SATISFIED, OPERATIONAL, "SW §23.9 calibration status",
                                                   "the record names an accepted-calibration record, but none is in effect")
    elif cal_ahead:
        p["accepted_calibration_record"] = _prereq(NOT_ESTABLISHED, OPERATIONAL, "SW §23.9 calibration status",
                                                   f"a value in effect is recorded as accepted at {calibration_accepted_utc}, after the time of this evaluation")
    else:
        p["accepted_calibration_record"] = match_prereq(cal, "SW §23.9 calibration status", "accepted-calibration record")
    signs = doc["motor_direction_encoder_sign"]
    st, why = _claim(signs["left"]["qualified"] and signs["right"]["qualified"], gate("motor.closed_loop_nonzero"),
                     "VO-06 direction and encoder-sign qualification of both wheels")
    p["motor_direction_encoder_sign"] = _prereq(st, OPERATIONAL, "VO-06; V2-MOB-016; DD-01; ICP L-13", why)
    stated = tuple([signs[w][k] for w in ("left", "right")] for k in ("motor_sign", "encoder_sign"))
    in_effect = tuple(list(x) if x is not None else None for x in effective_signs)
    p["wheel_signs"] = _prereq(SATISFIED if stated == in_effect else MISMATCHED, OPERATIONAL, "VO-06; P-MOB-04",
                               "" if stated == in_effect else f"the record states motor and encoder signs {stated}, in effect are {in_effect}")
    open_loop = [w for w in ("left", "right") if not signs[w]["internal_negative_feedback"]["satisfied"]]
    p["internal_negative_feedback"] = _prereq(NOT_SATISFIED if open_loop else SATISFIED, OPERATIONAL, "VO-06; ICP §10.9, L-13, H-4",
                                              f"internal negative feedback not verified: {open_loop}" if open_loop else "")
    st, why = _claim(doc["startup_reset_behaviour"]["established"], None, "established start-up and reset behaviour")
    p["startup_reset_behaviour"] = _prereq(st, OPERATIONAL, "DD-01; HF-06; ICP L-11", why)
    elec = doc["electrical_safety_prerequisites"]
    for key, basis in (("isolation_method", "HW §19.4 DD-01 F1 (before powered motor commissioning); ICP L-10, L-10V"),
                       ("defined_startup_states", "HW §19.4 DD-01 F2 (before powered motor operation); ICP L-11"),
                       ("restart_prevention", "ICP §10.7, §17.2 v1 (RP, commissioning profile)"),
                       ("independent_stop", "ICP OD-03, L-17 F3 for the restricted, supervised envelope "
                                            "(any operational motion, PQR v1 and later)")):
        st, why = _claim(elec[key]["satisfied"], None, f"the electrical prerequisite {key} as satisfied")
        p[f"electrical.{key}"] = _prereq(st, OPERATIONAL, basis, why)
    env = doc["environmental_restrictions"]
    surfaces, stops = env["surfaces"], elec["stop_configurations"]
    gaps = [f"{s} without an independent stop qualified in {oc}" for s, oc in (("STAND", "OC-B"), ("FLOOR", "OC-F")) if s in surfaces and oc not in stops]
    if floor and elec.get("restart_prevention_operational_evidence") is None:
        gaps.append("FLOOR without restart-prevention evidence of the operational profile (ICP §17.2 stage C)")
    if not surfaces:
        gaps.append("the record names no surface")
    p["electrical.surface"] = _prereq(NOT_SATISFIED if gaps else SATISFIED, OPERATIONAL, "ICP §17.2 stages B and C; H-7, H-7F", "; ".join(gaps))
    pw = doc["power_system_qualification"]
    st, why = _claim(pw["battery_calibration_accepted"], gate("motion.operational"),
                     "an accepted battery measurement calibration")
    p["power.battery_calibration"] = _prereq(st, OPERATIONAL, "V2-PWR-013; C5; ICP L-16", why)
    st, why = _claim(pw["policy_thresholds_accepted"], policy_parameters, "accepted battery policy thresholds")
    p["power.policy_thresholds"] = _prereq(st, OPERATIONAL, "V2-PWR-013; P-PWR-05 to -08; ICP L-16", why)
    st, why = _envelope(doc["qualified_operating_envelope"])
    p["qualified_operating_envelope"] = _prereq(st, OPERATIONAL, "SW §23.9 envelope clamp (§23.4)", why)
    maps = doc["environmental_restrictions"]["map_ids"]
    p["environment.operating_area"] = _prereq(SATISFIED if env["rooms"] else NOT_SATISFIED, OPERATIONAL, "ICP §17.2 v1",
                                              "" if env["rooms"] else "the record names no room in which operation is permitted")
    area = [w for w, x in (("map", maps), ("validated route", env["route_ids"])) if not x]
    p["environment.mission_area"] = _prereq(
        NOT_SATISFIED if area else SATISFIED, ("mission",), "SW §23.9 environmental restrictions; ICP §17.2 v2, v3",
        f"the record names no {' and no '.join(area)} for navigation" if area else "")

    basis = _latest(accepted["accepted_utc"] if accepted else None, overrides_created_utc)
    with_calibration = _latest(basis, calibration_accepted_utc)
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
    restrictions = [UNRESTRICTED_AUTONOMY]
    if stage in STAGE_RESTRICTION:
        restrictions.append(STAGE_RESTRICTION[stage])
    restrictions.append("Billie may not be free in the operating area (R-7)")
    if surfaces == ["STAND"]:
        restrictions.append("stand only: driven wheels off the floor, robot secured, OC-B (ICP §17.2 stage B); software cannot sense this")
    if env["rooms"]:
        restrictions.append(f"rooms: {sorted(env['rooms'])}")
    if env["route_ids"]:
        restrictions.append(f"routes: {sorted(env['route_ids'])}")
    if env["map_ids"]:
        restrictions.append(f"maps: {sorted(env['map_ids'])}")
    if env["floor_types"]:
        restrictions.append(f"floor types: {sorted(env['floor_types'])}")
    # The two parts of VO-06, and the identities it holds for: no entry can waive them (L-13, H-4).
    unproven = [f"{k} {p[k]['status']}" for k in ("motor_direction_encoder_sign", "internal_negative_feedback", "wheel_signs", "hardware_applicability",
                                                  "firmware_applicability") if p[k]["status"] != SATISFIED] + (["accepted calibration dated after this evaluation"] if cal_ahead else [])
    acts = [] if order != SUPERSESSION_CONSISTENT else [
        _activity(a, motion_relevant_sha256, running_firmware, running_hardware, unproven, with_calibration if _nonzero_m(a) else basis) for a in doc["authorized_commissioning_activities"]]
    reasons += [f"{a['activity']} not in force: {'; '.join(a['reasons'])}" for a in acts if not a["in_force"]]
    return _status(RECORD_VALID, supersession=order, acceptance_decision=accepted["decision"] if accepted else None,
                   accepted_utc=parse_timestamp(accepted["accepted_utc"]).isoformat() if accepted else None, hardware_match=hw, record_version=version, record_sha256=sha, qualification_stage=stage,
                   mission_scope=MISSION_SCOPE[stage], firmware_match=fw, configuration_match=cfg,
                   accepted_calibration_match=cal, declared_modes=declared, prerequisites=p, modes=modes,
                   mode_valid_from_utc={m: with_calibration for m in MODES},
                   manual_authorized=modes["manual"]["qualified"], mission_authorized=modes["mission"]["qualified"],
                   qualified_envelope=_qualified_limits(doc["qualified_operating_envelope"]), map_ids=sorted(maps),
                   restrictions=restrictions, authorized_activities=[a["activity"] for a in acts if a["in_force"]], activities=acts,
                   reasons=reasons)
