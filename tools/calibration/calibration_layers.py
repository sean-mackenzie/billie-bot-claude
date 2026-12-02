#!/usr/bin/env python3
"""Calibration / override layer groundwork (EBR corrective action T07).

Three layers, highest precedence first:

    temporary_override    site-local, expiring, never committed (gitignored; outside the repo)
    accepted_calibration  measured on the robot, owner-accepted, evidence-referenced, tied to a
                          CAD-to-ROS baseline tag
    nominal               the approved baseline value, read from its single owner file

This module validates layer files and resolves effective values with provenance. It is NOT
wired into any ROS node or launch file. It writes nothing into the 18 protected baseline files.

Usage (repository root):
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

import yaml

REGISTRY_REL = "tools/calibration/parameter_registry.yaml"
LAYERS = ("temporary_override", "accepted_calibration")
REQUIRED = {
    "accepted_calibration": ("value", "unit", "procedure", "measured_utc", "evidence", "accepted_by", "accepted_utc"),
    "temporary_override": ("value", "unit", "reason", "author", "created_utc", "expires_utc"),
}
# geometry.yaml's built-in calibration slots (written by the CAD pipeline's merge step). While this
# layer is adopted they must stay null, otherwise a parameter would have two calibration owners.
IN_FILE_CALIBRATION_SLOTS = {
    "drive.wheel_radius": "drive_geometry.calibration.wheel_radius",
    "drive.wheel_separation": "drive_geometry.calibration.wheel_separation",
    "frames.imu_link.rpy": "frames.imu_link.calibration",
}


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
    if isinstance(v, dt.datetime):
        t = v
    elif isinstance(v, str):
        t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    else:
        raise ValueError(f"not a timestamp: {v!r}")
    if t.tzinfo is None:
        raise ValueError(f"timestamp {v!r} has no timezone (use UTC, e.g. 2027-01-01T12:00:00Z)")
    return t.astimezone(dt.timezone.utc)


def check_value(spec: dict[str, Any], value: Any) -> str | None:
    """Return an error message when `value` does not fit the parameter kind/constraint."""
    if spec["kind"] == "scalar":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return f"expected a finite number, got {value!r}"
        if spec.get("constraint") == "positive" and value <= 0:
            return f"must be > 0, got {value!r}"
    elif spec["kind"] == "vector3":
        if not (isinstance(value, list) and len(value) == 3
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in value)):
            return f"expected a list of 3 finite numbers, got {value!r}"
        if spec.get("constraint") == "angle" and any(abs(x) > math.pi + 1e-9 for x in value):
            return f"angles must lie in [-pi, pi] rad, got {value!r}"
    else:
        return f"unknown parameter kind {spec['kind']!r}"
    return None


# --------------------------------------------------------------------------------- registry
def load_registry(repo: Path) -> dict[str, Any]:
    reg = yaml.safe_load((repo / REGISTRY_REL).read_text(encoding="utf-8"))
    for pid, spec in reg["parameters"].items():
        for k in ("kind", "unit", "constraint", "procedure", "nominal"):
            if k not in spec:
                raise ValueError(f"registry: {pid} lacks {k!r}")
    return reg


def current_baseline_tag(repo: Path, reg: dict[str, Any]) -> str:
    return yaml.safe_load((repo / reg["baseline_policy"]).read_text(encoding="utf-8"))["anchor"]["tag"]


def nominal_value(repo: Path, spec: dict[str, Any]) -> Any:
    nom = spec["nominal"]
    if "code_constant" in nom:
        src = (repo / nom["file"]).read_text(encoding="utf-8")
        if nom["pattern"] not in src:
            raise ValueError(f"code constant pattern {nom['pattern']!r} no longer found in {nom['file']}")
        return nom["code_constant"]
    return get_path(yaml.safe_load((repo / nom["file"]).read_text(encoding="utf-8")), nom["key"])


def check_ownership(repo: Path, reg: dict[str, Any]) -> list[Issue]:
    """Single-owner rule: every consumer copy equals the nominal, and no second calibration owner."""
    issues: list[Issue] = []
    for pid, spec in reg["parameters"].items():
        try:
            nominal = nominal_value(repo, spec)
        except (KeyError, ValueError, FileNotFoundError) as exc:
            issues.append(Issue("ERROR", pid, f"nominal value unreadable: {exc}"))
            continue
        if (err := check_value(spec, nominal)) is not None:
            issues.append(Issue("ERROR", pid, f"nominal value invalid: {err}"))
        for c in spec.get("consumers", []):
            try:
                copy = get_path(yaml.safe_load((repo / c["file"]).read_text(encoding="utf-8")), c["key"])
            except (KeyError, FileNotFoundError) as exc:
                issues.append(Issue("ERROR", pid, f"consumer {c['file']}:{c['key']} unreadable: {exc}"))
                continue
            if not math.isclose(float(copy), float(nominal), abs_tol=1e-12):
                issues.append(Issue("ERROR", pid, f"consumer {c['file']}:{c['key']} = {copy} differs from the nominal {nominal}"))
    geom_rel = "billiebot_ws/src/billiebot_description/config/geometry.yaml"
    geom = yaml.safe_load((repo / geom_rel).read_text(encoding="utf-8"))
    for pid, key in IN_FILE_CALIBRATION_SLOTS.items():
        try:
            slot = get_path(geom, key)
        except KeyError:
            continue
        if slot is not None:
            issues.append(Issue("ERROR", pid, f"{geom_rel}:{key} holds a calibration ({slot!r}). The calibration layer is the only "
                                              "calibration owner; in-file calibration would also break Tier 1 protection"))
    return issues


# ----------------------------------------------------------------------------------- layers
def load_layer(path: Path) -> Layer:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return Layer(kind=data.get("layer", "<missing>"), path=str(path), data=data)


def validate_layer(layer: Layer, reg: dict[str, Any], baseline_tag: str, now: dt.datetime) -> list[Issue]:
    issues: list[Issue] = []
    d, where = layer.data, layer.path
    if d.get("schema_version") != 1:
        issues.append(Issue("ERROR", where, f"schema_version must be 1, got {d.get('schema_version')!r}"))
    if layer.kind not in LAYERS:
        issues.append(Issue("ERROR", where, f"layer must be one of {LAYERS}, got {layer.kind!r}"))
        return issues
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
        if not isinstance(rec, dict):
            issues.append(Issue("ERROR", w, "record must be a mapping"))
            continue
        missing = [k for k in REQUIRED[layer.kind] if k not in rec]
        if missing:
            issues.append(Issue("ERROR", w, f"missing required fields {missing}"))
        if rec.get("unit") is not None and rec.get("unit") != spec["unit"]:
            issues.append(Issue("ERROR", w, f"unit {rec.get('unit')!r} != registry unit {spec['unit']!r}"))
        if "value" in rec:
            if rec["value"] is None:
                if not illustrative:
                    issues.append(Issue("ERROR", w, "value is null (placeholders are allowed only in illustrative files)"))
            elif (err := check_value(spec, rec["value"])) is not None:
                issues.append(Issue("ERROR", w, err))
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
        if layer.kind == "temporary_override" and {"created_utc", "expires_utc"} <= stamps.keys():
            if stamps["expires_utc"] <= stamps["created_utc"]:
                issues.append(Issue("ERROR", w, "expires_utc must be after created_utc"))
            elif stamps["expires_utc"] <= now and not illustrative:
                issues.append(Issue("WARNING", w, f"expired at {stamps['expires_utc'].isoformat()}; ignored by the resolver"))
        if layer.kind == "accepted_calibration" and {"measured_utc", "accepted_utc"} <= stamps.keys() \
                and stamps["accepted_utc"] < stamps["measured_utc"]:
            issues.append(Issue("ERROR", w, "accepted_utc is before measured_utc"))
    return issues


def resolve(repo: Path, reg: dict[str, Any], accepted: Layer | None = None, override: Layer | None = None,
            now: dt.datetime | None = None) -> tuple[dict[str, Resolved], list[Issue]]:
    """Effective value per parameter: valid, unexpired override > valid accepted calibration > nominal.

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
        if layer.kind != expected:
            raise ValueError(f"{layer.path}: expected layer {expected!r}, got {layer.kind!r}")
        if layer.data.get("illustrative") is not False:
            raise ValueError(f"{layer.path}: illustrative/template files cannot be used as a real {expected} layer")
        issues += validate_layer(layer, reg, tag, now)
    errors = [i for i in issues if i.level == "ERROR"]
    if errors:
        raise ValueError("calibration layers invalid:\n  " + "\n  ".join(map(str, errors)))
    out: dict[str, Resolved] = {}
    for pid, spec in reg["parameters"].items():
        nominal = nominal_value(repo, spec)
        res = Resolved(pid, nominal, spec["unit"], "nominal", nominal, spec["nominal"].get("provenance", ""))
        acc = (accepted.data["entries"].get(pid) if accepted else None)
        if acc is not None:
            res = Resolved(pid, acc["value"], spec["unit"], "accepted_calibration", nominal,
                           f"{acc['procedure']} measured {acc['measured_utc']}, accepted by {acc['accepted_by']}; evidence {acc['evidence']}")
        ovr = (override.data["entries"].get(pid) if override else None)
        if ovr is not None:
            if parse_utc(ovr["expires_utc"]) > now:
                res = Resolved(pid, ovr["value"], spec["unit"], "temporary_override", nominal,
                               f"override by {ovr['author']} until {ovr['expires_utc']}: {ovr['reason']}")
        out[pid] = res
    return out, [i for i in issues if i.level == "WARNING"]


# -------------------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Calibration/override layer tools (groundwork; no runtime integration).")
    ap.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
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
    reg = load_registry(repo)
    now = dt.datetime.now(dt.timezone.utc)
    if a.cmd == "check-ownership":
        issues = check_ownership(repo, reg)
    elif a.cmd == "validate":
        tag = current_baseline_tag(repo, reg)
        issues = [i for f in a.files for i in validate_layer(load_layer(f), reg, tag, now)]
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
