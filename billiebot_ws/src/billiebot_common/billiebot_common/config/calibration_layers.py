"""Parameter registry and calibration/override layers (Option C+; SW §26; EBR-F03, T07).

Three layers, highest precedence first:

    temporary_override    site-local, expiring, never committed (gitignored; outside the repo)
    accepted_calibration  measured on the robot, owner-accepted, evidence-referenced, tied to a
                          CAD-to-ROS baseline tag
    nominal               the approved baseline value, read from its single owner

This module is the layer library: registry loading and checks, layer validation and the
calibration-parameter resolution of the original groundwork (`resolve`). The launch-time resolver
that produces the effective configuration, overlays and identity is `resolver.py`, built on it.
It never writes into the 18 protected baseline files.

Moved from tools/calibration/calibration_layers.py in INC-1; that path remains as a compatible
command. Usage (configuration root = repository checkout):
    python tools/calibration/calibration_layers.py check-ownership
    python tools/calibration/calibration_layers.py validate FILE [FILE ...]
    python tools/calibration/calibration_layers.py resolve [--accepted FILE] [--override FILE]
(--override defaults to $BILLIEBOT_CALIBRATION_OVERRIDE when set.)
"""

from __future__ import annotations

import argparse
import datetime as dt
import math
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import strict_yaml
from .schema import parse_timestamp

REGISTRY_REL = "billiebot_ws/src/billiebot_common/config/parameter_registry.yaml"
GEOMETRY_REL = "billiebot_ws/src/billiebot_description/config/geometry.yaml"
LAYERS = ("temporary_override", "accepted_calibration")
REQUIRED = {
    "accepted_calibration": ("value", "unit", "procedure", "measured_utc", "evidence", "accepted_by", "accepted_utc"),
    "temporary_override": ("value", "unit", "reason", "author", "created_utc", "expires_utc"),
}
OPTIONAL = {
    "accepted_calibration": ("method", "uncertainty", "record_id", "notes"),
    "temporary_override": ("notes",),
}
LAYER_TOP_KEYS = {
    "accepted_calibration": {"schema_version", "layer", "illustrative", "baseline_tag", "entries"},
    "temporary_override": {"schema_version", "layer", "illustrative", "entries"},
}
CHANGE_CLASSES = ("RT", "RS", "RQ", "EA")
KINDS = ("scalar", "integer", "vector3", "sign_pair")
PARAMETER_KEYS = {"register", "kind", "unit", "constraint", "range", "required", "change_class", "motion_relevant",
                  "calibration_eligible", "override_eligible", "site_settable", "procedure", "nominal", "consumers",
                  "legacy_copies", "ros_parameters", "notes"}
# Owner formats whose parameters may never be overridden (SW §26.3; V2-CFG-006).
NO_OVERRIDE_OWNERS = {"motor_nano_firmware", "safety_timing", "motion_envelopes", "power_policy", "site"}
# geometry.yaml's built-in calibration slots (written by the CAD pipeline's merge step). While this
# layer is adopted they must stay null, otherwise a parameter would have two calibration owners
# (V2-CFG-011).
IN_FILE_CALIBRATION_SLOTS = {
    "drive.wheel_radius": "drive_geometry.calibration.wheel_radius",
    "drive.wheel_separation": "drive_geometry.calibration.wheel_separation",
    "frames.imu_link.rpy": "frames.imu_link.calibration",
    "frames.thermal_link.rpy": "frames.thermal_link.calibration",
    "frames.oakd_link.rpy": "frames.oakd_link.calibration",
}


class NotEstablished(LookupError):
    """The parameter's owner is not implemented yet, so it has no nominal value."""


@dataclass
class Issue:
    level: str  # ERROR | WARNING
    where: str
    msg: str

    def __str__(self) -> str:
        return f"{self.level:7} {self.where}: {self.msg}"


@dataclass
class Resolved:
    parameter: str
    value: Any
    unit: str
    layer: str
    nominal: Any
    detail: str


@dataclass
class Layer:
    kind: str
    path: str
    data: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------------- helpers
def get_path(doc: Any, dotted: str) -> Any:
    cur = doc
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise KeyError(dotted)
        cur = cur[part]
    return cur


def parse_utc(v: Any) -> dt.datetime:
    return parse_timestamp(v)


def _finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_value(spec: dict[str, Any], value: Any) -> str | None:
    """Return an error message when `value` does not fit the parameter kind/constraint/range."""
    kind = spec["kind"]
    if kind in ("scalar", "integer"):
        if not _finite(value):
            return f"expected a finite number, got {value!r}"
        if kind == "integer" and float(value) != int(value):
            return f"expected an integer, got {value!r}"
        if spec.get("constraint") == "positive" and value <= 0:
            return f"must be > 0, got {value!r}"
        rng = spec.get("range")
        if rng is not None and not (rng[0] <= value <= rng[1]):
            return f"{value!r} is outside the plausible range [{rng[0]}, {rng[1]}] {spec['unit']}"
    elif kind == "vector3":
        if not (isinstance(value, list) and len(value) == 3 and all(_finite(x) for x in value)):
            return f"expected a list of 3 finite numbers, got {value!r}"
        if spec.get("constraint") == "angle" and any(abs(x) > math.pi + 1e-9 for x in value):
            return f"angles must lie in [-pi, pi] rad, got {value!r}"
    elif kind == "sign_pair":
        if not (isinstance(value, list) and len(value) == 2 and all(_finite(x) and x in (-1, 1) for x in value)):
            return f"expected [left, right] with each sign +1 or -1, got {value!r}"
    else:
        return f"unknown parameter kind {kind!r}"
    return None


def normalize(spec: dict[str, Any], value: Any) -> Any:
    """Canonical Python type for a valid value (float for scalars, int for integers and signs)."""
    if value is None:
        return None
    kind = spec["kind"]
    if kind == "scalar":
        return float(value)
    if kind == "integer":
        return int(value)
    if kind == "vector3":
        return [float(x) for x in value]
    if kind == "sign_pair":
        return [int(x) for x in value]
    return value


def _load_yaml(path: Path, where: str | None = None) -> Any:
    return strict_yaml.load(path, where)


# --------------------------------------------------------------------------------- registry
def registry_errors(reg: dict[str, Any]) -> list[str]:
    """Structural checks of the registry itself: one owner per parameter, valid schema fields."""
    errs: list[str] = []
    owners = reg.get("owners", {})
    nominal_keys: dict[tuple, str] = {}
    ros_targets: dict[tuple, str] = {}
    for pid, spec in reg.get("parameters", {}).items():
        unknown = set(spec) - PARAMETER_KEYS
        if unknown:
            errs.append(f"{pid}: unknown registry fields {sorted(unknown)}")
        for k in ("kind", "unit", "constraint", "nominal", "required", "change_class", "motion_relevant",
                  "calibration_eligible", "override_eligible"):
            if k not in spec:
                errs.append(f"{pid}: lacks {k!r}")
        if spec.get("kind") not in KINDS:
            errs.append(f"{pid}: kind {spec.get('kind')!r} is not one of {KINDS}")
        if spec.get("change_class") not in CHANGE_CLASSES:
            errs.append(f"{pid}: change_class {spec.get('change_class')!r} is not one of {CHANGE_CLASSES}")
        if spec.get("calibration_eligible") and "procedure" not in spec:
            errs.append(f"{pid}: calibration-eligible parameters need a procedure")
        nom = spec.get("nominal") or {}
        owner = nom.get("owner")
        if owner not in owners:
            errs.append(f"{pid}: nominal owner {owner!r} is not declared under owners")
        forms = [f for f in ("key", "keys", "code_constant", "value") if f in nom]
        if len(forms) > 1:
            errs.append(f"{pid}: nominal has more than one source {forms}")
        if owner in NO_OVERRIDE_OWNERS and spec.get("override_eligible"):
            errs.append(f"{pid}: parameters owned by {owner} can never be override-eligible")
        if spec.get("change_class") == "EA" and spec.get("override_eligible"):
            errs.append(f"{pid}: engineering-authorized parameters can never be override-eligible")
        if spec.get("site_settable") and owner != "site":
            errs.append(f"{pid}: site-settable parameters must be owned by the site configuration")
        if owner == "site" and not spec.get("site_settable"):
            errs.append(f"{pid}: owned by the site configuration but not site-settable")
        if spec.get("site_settable") and spec.get("change_class") in ("EA",):
            errs.append(f"{pid}: the site configuration cannot hold engineering-authorized parameters")
        if spec.get("site_settable") and "range" not in spec:
            errs.append(f"{pid}: site-settable parameters need tracked bounds (range)")
        for key in ([nom["key"]] if "key" in nom else nom.get("keys", [])):
            ref = (nom.get("file"), key)
            if ref in nominal_keys:
                errs.append(f"{pid}: {ref[0]}:{key} is already the nominal owner of {nominal_keys[ref]} "
                            "(a value with two owners)")
            nominal_keys[ref] = pid
        for t in spec.get("ros_parameters", []):
            ref = (t.get("node"), t.get("name"))
            if ref in ros_targets:
                errs.append(f"{pid}: ROS parameter {ref[0]}.{ref[1]} is already set from {ros_targets[ref]}")
            ros_targets[ref] = pid
    for fid, fn in reg.get("functions", {}).items():
        for pid in fn.get("requires_accepted", []):
            if pid not in reg.get("parameters", {}):
                errs.append(f"function {fid}: requires unknown parameter {pid}")
            elif not reg["parameters"][pid].get("calibration_eligible"):
                errs.append(f"function {fid}: {pid} cannot be accepted (not calibration-eligible)")
    return errs


def load_registry(repo: Path) -> dict[str, Any]:
    reg = _load_yaml(repo / REGISTRY_REL, REGISTRY_REL)
    errs = registry_errors(reg)
    if errs:
        raise ValueError("registry invalid:\n  " + "\n  ".join(errs))
    return reg


def calibration_parameters(reg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {pid: s for pid, s in reg["parameters"].items() if s.get("calibration_eligible")}


def current_baseline_tag(repo: Path, reg: dict[str, Any]) -> str:
    return _load_yaml(repo / reg["baseline_policy"])["anchor"]["tag"]


def _read_key(repo: Path, rel: str, key: str) -> Any:
    return get_path(_load_yaml(repo / rel, rel), key)


def nominal_value(repo: Path, spec: dict[str, Any]) -> Any:
    """The nominal value from the parameter's single owner. Raises NotEstablished for owners that
    are only read by the full resolver (V2 parameter files, site configuration)."""
    nom = spec["nominal"]
    if "value" in nom:
        return nom["value"]
    if "code_constant" in nom:
        src = (repo / nom["file"]).read_text(encoding="utf-8")
        if nom["pattern"] not in src:
            raise ValueError(f"code constant pattern {nom['pattern']!r} no longer found in {nom['file']}")
        return nom["code_constant"]
    if "keys" in nom:
        doc = _load_yaml(repo / nom["file"], nom["file"])
        return [get_path(doc, k) for k in nom["keys"]]
    if "key" in nom:
        return _read_key(repo, nom["file"], nom["key"])
    raise NotEstablished(f"owner {nom.get('owner')!r} is resolved by the configuration resolver")


def _copy_value(repo: Path, c: dict[str, Any]) -> Any:
    if "code_constant" in c:
        src = (repo / c["file"]).read_text(encoding="utf-8")
        if c["pattern"] not in src:
            raise ValueError(f"code constant pattern {c['pattern']!r} no longer found in {c['file']}")
        return c["code_constant"]
    return _read_key(repo, c["file"], c["key"])


def check_ownership(repo: Path, reg: dict[str, Any]) -> list[Issue]:
    """Single-owner rule: every consumer copy equals the nominal, and no second calibration owner.
    Legacy copies are not authoritative; a divergence is reported as a warning."""
    issues: list[Issue] = []
    for pid, spec in reg["parameters"].items():
        try:
            nominal = nominal_value(repo, spec)
        except NotEstablished:
            continue
        except (KeyError, ValueError, FileNotFoundError) as exc:
            issues.append(Issue("ERROR", pid, f"nominal value unreadable: {exc}"))
            continue
        if (err := check_value(spec, nominal)) is not None:
            issues.append(Issue("ERROR", pid, f"nominal value invalid: {err}"))
            continue
        for c in spec.get("consumers", []):
            try:
                copy = _copy_value(repo, c)
            except (KeyError, ValueError, FileNotFoundError) as exc:
                issues.append(Issue("ERROR", pid, f"consumer {c['file']}:{c.get('key')} unreadable: {exc}"))
                continue
            if normalize(spec, copy) != normalize(spec, nominal):
                issues.append(Issue("ERROR", pid, f"consumer {c['file']}:{c['key']} = {copy} differs from the nominal {nominal}"))
        for c in spec.get("legacy_copies", []):
            label = f"legacy copy {c['file']}:{c.get('key', c.get('pattern'))} (not authoritative)"
            try:
                copy = _copy_value(repo, c)
            except (KeyError, ValueError, FileNotFoundError) as exc:
                issues.append(Issue("WARNING", pid, f"{label}: {exc}"))
                continue
            if not math.isclose(float(copy), float(nominal), abs_tol=1e-12):
                issues.append(Issue("WARNING", pid, f"{label} = {copy} differs from the nominal {nominal}"))
    geom = _load_yaml(repo / GEOMETRY_REL, GEOMETRY_REL)
    for pid, key in IN_FILE_CALIBRATION_SLOTS.items():
        try:
            slot = get_path(geom, key)
        except KeyError:
            continue
        if slot is not None:
            issues.append(Issue("ERROR", pid, f"{GEOMETRY_REL}:{key} holds a calibration ({slot!r}). The calibration layer is the only "
                                              "calibration owner; in-file calibration would also break Tier 1 protection"))
    return issues


# ----------------------------------------------------------------------------------- layers
def load_layer(path: Path) -> Layer:
    data = _load_yaml(Path(path)) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a layer file must be a mapping")
    return Layer(kind=data.get("layer", "<missing>"), path=str(path), data=data)


def validate_layer(layer: Layer, reg: dict[str, Any], baseline_tag: str, now: dt.datetime) -> list[Issue]:
    issues: list[Issue] = []
    d, where = layer.data, layer.path
    if d.get("schema_version") != 1:
        issues.append(Issue("ERROR", where, f"schema_version must be 1, got {d.get('schema_version')!r}"))
    if layer.kind not in LAYERS:
        issues.append(Issue("ERROR", where, f"layer must be one of {LAYERS}, got {layer.kind!r}"))
        return issues
    for k in sorted(set(d) - LAYER_TOP_KEYS[layer.kind]):
        issues.append(Issue("ERROR", where, f"unknown key {k!r}"))
    illustrative = d.get("illustrative")
    if not isinstance(illustrative, bool):
        issues.append(Issue("ERROR", where, "`illustrative` must be true or false"))
    entries = d.get("entries")
    if not isinstance(entries, dict):
        issues.append(Issue("ERROR", where, "`entries` must be a mapping of parameter id -> record"))
        return issues
    if layer.kind == "accepted_calibration":
        if d.get("baseline_tag") is None:
            issues.append(Issue("ERROR", where, "baseline_tag is required (the CAD-to-ROS baseline the measurements apply to)"))
        elif d["baseline_tag"] != baseline_tag and not illustrative:
            issues.append(Issue("ERROR", where, f"stale: measured against {d['baseline_tag']}, current baseline is {baseline_tag}; "
                                                "re-verify and re-accept"))
    for pid, rec in entries.items():
        w = f"{where}:{pid}"
        spec = reg["parameters"].get(pid)
        if spec is None:
            issues.append(Issue("ERROR", w, "unknown parameter (not in the registry)"))
            continue
        if layer.kind == "accepted_calibration" and not spec.get("calibration_eligible"):
            issues.append(Issue("ERROR", w, f"not calibration-eligible (change class {spec['change_class']}); "
                                            "it cannot be set by an accepted calibration record"))
            continue
        if layer.kind == "temporary_override" and not spec.get("override_eligible"):
            issues.append(Issue("ERROR", w, f"not override-eligible (owner {spec['nominal'].get('owner')}, change class "
                                            f"{spec['change_class']}): safety timing, authorization conditions, envelopes and "
                                            "firmware-bound values can never be overridden (V2-CFG-006)"))
            continue
        if not isinstance(rec, dict):
            issues.append(Issue("ERROR", w, "record must be a mapping"))
            continue
        missing = [k for k in REQUIRED[layer.kind] if k not in rec]
        if missing:
            issues.append(Issue("ERROR", w, f"missing required fields {missing}"))
        unknown = sorted(set(rec) - set(REQUIRED[layer.kind]) - set(OPTIONAL[layer.kind]))
        if unknown:
            issues.append(Issue("ERROR", w, f"unknown fields {unknown}"))
        if rec.get("unit") is not None and rec.get("unit") != spec["unit"]:
            issues.append(Issue("ERROR", w, f"unit {rec.get('unit')!r} != registry unit {spec['unit']!r}"))
        if "value" in rec:
            if rec["value"] is None:
                if not illustrative:
                    issues.append(Issue("ERROR", w, "value is null (placeholders are allowed only in illustrative files)"))
            elif (err := check_value(spec, rec["value"])) is not None:
                issues.append(Issue("ERROR", w, err))
        for k in ("author", "reason", "evidence", "accepted_by"):
            if k in rec and not illustrative and not (isinstance(rec[k], str) and rec[k].strip()):
                issues.append(Issue("ERROR", w, f"{k} must be a non-empty text"))
        if layer.kind == "accepted_calibration" and "procedure" in rec and rec["procedure"] != spec["procedure"].split()[0]:
            issues.append(Issue("WARNING", w, f"procedure {rec['procedure']!r} differs from the registry's {spec['procedure']!r}"))
        stamp_keys = ("measured_utc", "accepted_utc") if layer.kind == "accepted_calibration" else ("created_utc", "expires_utc")
        stamps: dict[str, dt.datetime] = {}
        for k in stamp_keys:
            if rec.get(k) is not None:
                try:
                    stamps[k] = parse_utc(rec[k])
                except ValueError as exc:
                    issues.append(Issue("ERROR", w, f"{k}: {exc}"))
            elif k in rec and not illustrative:
                issues.append(Issue("ERROR", w, f"{k} is null"))
        if layer.kind == "temporary_override" and {"created_utc", "expires_utc"} <= stamps.keys():
            if stamps["expires_utc"] <= stamps["created_utc"]:
                issues.append(Issue("ERROR", w, "expires_utc must be after created_utc"))
            elif stamps["created_utc"] > now and not illustrative:
                issues.append(Issue("ERROR", w, f"created_utc {rec['created_utc']} lies in the future"))
            elif stamps["expires_utc"] <= now and not illustrative:
                issues.append(Issue("WARNING", w, f"expired at {stamps['expires_utc'].isoformat()}; ignored by the resolver"))
        if layer.kind == "accepted_calibration" and {"measured_utc", "accepted_utc"} <= stamps.keys() \
                and stamps["accepted_utc"] < stamps["measured_utc"]:
            issues.append(Issue("ERROR", w, "accepted_utc is before measured_utc"))
    return issues


def check_layer_slot(layer: Layer, expected: str) -> None:
    if layer.kind != expected:
        raise ValueError(f"{layer.path}: expected layer {expected!r}, got {layer.kind!r}")
    if layer.data.get("illustrative") is not False:
        raise ValueError(f"{layer.path}: illustrative/template files cannot be used as a real {expected} layer")


def resolve(repo: Path, reg: dict[str, Any], accepted: Layer | None = None, override: Layer | None = None,
            now: dt.datetime | None = None) -> tuple[dict[str, Resolved], list[Issue]]:
    """Effective value per calibration parameter: valid, unexpired override > valid accepted
    calibration > nominal. (The full configuration, with every registry parameter, is produced by
    resolver.resolve_configuration.)

    Raises ValueError if any supplied layer has ERROR-level issues, if an illustrative file is
    supplied as a real layer, or if a layer is passed in the wrong slot. Nothing is silently
    downgraded.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    tag = current_baseline_tag(repo, reg)
    issues = check_ownership(repo, reg)
    for layer, expected in ((accepted, "accepted_calibration"), (override, "temporary_override")):
        if layer is None:
            continue
        check_layer_slot(layer, expected)
        issues += validate_layer(layer, reg, tag, now)
    errors = [i for i in issues if i.level == "ERROR"]
    if errors:
        raise ValueError("calibration layers invalid:\n  " + "\n  ".join(map(str, errors)))
    out: dict[str, Resolved] = {}
    for pid, spec in calibration_parameters(reg).items():
        nominal = normalize(spec, nominal_value(repo, spec))
        res = Resolved(pid, nominal, spec["unit"], "nominal", nominal, spec["nominal"].get("provenance", ""))
        acc = (accepted.data["entries"].get(pid) if accepted else None)
        if acc is not None:
            res = Resolved(pid, normalize(spec, acc["value"]), spec["unit"], "accepted_calibration", nominal,
                           f"{acc['procedure']} measured {acc['measured_utc']}, accepted by {acc['accepted_by']}; evidence {acc['evidence']}")
        ovr = (override.data["entries"].get(pid) if override else None)
        if ovr is not None:
            if parse_utc(ovr["expires_utc"]) > now:
                res = Resolved(pid, normalize(spec, ovr["value"]), spec["unit"], "temporary_override", nominal,
                               f"override by {ovr['author']} until {ovr['expires_utc']}: {ovr['reason']}")
        out[pid] = res
    return out, [i for i in issues if i.level == "WARNING"]


# -------------------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None, default_root: Path | None = None) -> int:
    ap = argparse.ArgumentParser(description="Calibration/override layer tools (the launch-time resolver is resolve_config).")
    env_root = os.environ.get("BILLIEBOT_CONFIG_ROOT")
    root_default = default_root or (Path(env_root) if env_root else None)
    ap.add_argument("--repo-root", type=Path, default=root_default, required=root_default is None,
                    help="configuration root: the repository checkout (default: $BILLIEBOT_CONFIG_ROOT)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-ownership")
    v = sub.add_parser("validate")
    v.add_argument("files", nargs="+", type=Path)
    r = sub.add_parser("resolve")
    r.add_argument("--accepted", type=Path)
    r.add_argument("--override", default=os.environ.get("BILLIEBOT_CALIBRATION_OVERRIDE") or None,
                   help="site-local override file (default: $BILLIEBOT_CALIBRATION_OVERRIDE; empty = none)")
    a = ap.parse_args(argv)
    repo = a.repo_root.resolve()
    try:
        reg = load_registry(repo)
    except ValueError as exc:
        print(exc)
        return 1
    now = dt.datetime.now(dt.timezone.utc)
    if a.cmd == "check-ownership":
        issues = check_ownership(repo, reg)
    elif a.cmd == "validate":
        tag = current_baseline_tag(repo, reg)
        issues = []
        for f in a.files:
            try:
                issues += validate_layer(load_layer(f), reg, tag, now)
            except ValueError as exc:
                issues.append(Issue("ERROR", str(f), str(exc)))
    else:
        try:
            table, issues = resolve(repo, reg, load_layer(a.accepted) if a.accepted else None,
                                    load_layer(Path(a.override)) if a.override and a.override.strip() else None, now)
        except ValueError as exc:
            print(exc)
            return 1
        for res in table.values():
            print(f"{res.parameter:34} {str(res.value):28} {res.unit:11} {res.layer:21} (nominal {res.nominal}) {res.detail}")
    for i in issues:
        print(i)
    errors = sum(i.level == "ERROR" for i in issues)
    print(f"{a.cmd}: {'FAIL' if errors else 'OK'} ({errors} errors, {len(issues) - errors} warnings)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
