"""Launch-time configuration resolver (SW §26.4; V2-CFG-001…-010; IF-FILE-01).

Inputs, all read-only, under one explicit configuration root (the repository checkout; the
development container mounts it at /repo). The command line (`resolve_config`) and the launch helper
(`launch_support.resolve_for_launch`) select them through the same function, `select_inputs`:

  input                 option / launch argument  environment default               otherwise
  configuration root    config_root               $BILLIEBOT_CONFIG_ROOT            error
  output directory      output_dir                $BILLIEBOT_RUNTIME_DIR            $XDG_RUNTIME_DIR/billiebot/config,
                                                                                    else a per-user temporary directory
  host role             host_role                 $BILLIEBOT_HOST_ROLE              development
  accepted calibration  accepted                  -                                 hardware/calibration/accepted_calibration.yaml
                                                                                    if present (none exists)
  temporary override    override                  $BILLIEBOT_CALIBRATION_OVERRIDE   none; local and untracked
  site configuration    site                      $BILLIEBOT_SITE_CONFIG            none
  PQR                   pqr                       -                                 hardware/calibration/physical_qualification.yaml
                                                                                    if present (none exists)
  firmware identity     firmware_identity         -                                 not established

An explicit, non-empty value wins over the environment default. The value `none` states that an
optional input is absent, even if an environment default or a default file exists.

Precedence: temporary_override > accepted_calibration > nominal. Any error, including an invalid
input found before resolution starts, fails resolution as a whole (exit status 2): nothing is written
and earlier generated outputs are removed, so that dependent nodes cannot start on stale or partial
configuration. A missing accepted calibration is not an error (the function that needs it is
inhibited; see `calibration_gates`), and a PQR problem is not an error (only operational
authorization is affected; see `qualification`).

Output-directory safety (`check_output_dir`, one check for every replacement and every cleanup: a
successful write, a failed resolution and a failed input selection, from the CLI or the launch
helper). An existing `effective` directory is replaced or removed only when it is a real directory
(not a symbolic link) outside the configuration root, carrying the resolver's marker whose manifest
lists every file in it, holding no symbolic link and nothing that is, by file identity, the
configuration root or a selected input (accepted calibration, temporary override, site file and the
directory of its secrets, PQR, firmware identity). Otherwise the invocation fails and nothing is
modified: an input or an unrelated directory is never deleted, moved or replaced to remove stale
output. Dependent nodes start only from the directory a successful resolution returns.

Outputs, written atomically to <output-dir>/effective/ (never inside the configuration root):
  effective_config.yaml        every parameter with value, layer and provenance
  identity.json                configuration identity (shared, host, motion-relevant) and status
  ros/all_nodes.yaml           configuration identity for every node
  ros/<node>.yaml              per-node parameter overlay, passed AFTER the node's nominal file
  nav2_overlay.yaml            navigation limits generated from the envelope (when established)
  description_args.yaml        robot-description arguments (calibrated frames, when accepted)
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import yaml

from . import calibration_layers as cl
from . import constraints, identity, local_files, pqr, strict_yaml
from .schema import parse_timestamp
from .site import SCHEMA_PATH as SITE_SCHEMA, SiteError, load_site

DEFAULT_ACCEPTED_REL = "hardware/calibration/accepted_calibration.yaml"
OUTPUT_SUBDIR = "effective"
HOST_ROLES = ("jetson", "pi", "development")
OVERRIDE_SUFFIX = ".calibration-override.yaml"
V2_FILE_KEYS = {"schema_version", "owner", "parameters"}
GENERATED_MARKER = ".billiebot-generated"  # JSON manifest of the generated files
GENERATOR = "billiebot_common.config.resolver"
ABSENT = "none"  # explicit absence of an optional input
INPUT_OPTIONS = ("config_root", "output_dir", "host_role", "accepted", "override", "site", "pqr", "firmware_identity")
ENVIRONMENT = {"config_root": "BILLIEBOT_CONFIG_ROOT", "output_dir": "BILLIEBOT_RUNTIME_DIR",
               "host_role": "BILLIEBOT_HOST_ROLE", "override": "BILLIEBOT_CALIBRATION_OVERRIDE",
               "site": "BILLIEBOT_SITE_CONFIG"}


class ResolutionError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("configuration resolution failed:\n  " + "\n  ".join(errors))
        self.errors = errors


@dataclass
class ResolverInputs:
    config_root: Path
    host_role: str = "development"
    accepted: Path | None = None
    override: Path | None = None
    site: Path | None = None
    pqr: Path | None = None
    firmware_identity: dict[str, Any] | None = None
    hardware_identity: dict[str, Any] | None = None  # from the same deployment record: {harness_identity, dd01_identity}
    now: dt.datetime | None = None
    use_default_paths: bool = True
    protected: tuple[Path, ...] = ()  # further input files never touched by output handling (firmware identity)


@dataclass
class Resolution:
    effective: dict[str, dict[str, Any]]
    identity: dict[str, Any]
    ros_overlays: dict[str, dict[str, Any]]
    nav2_overlay: dict[str, Any] | None
    description_frames: dict[str, list[float]]
    warnings: list[str] = field(default_factory=list)
    config_root: Path | None = None


# -------------------------------------------------------------------------------- utilities
def find_config_root(explicit: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    env = os.environ if env is None else env
    root = explicit or env.get("BILLIEBOT_CONFIG_ROOT")
    if not root:
        raise ResolutionError(["configuration root not given: pass --config-root or set BILLIEBOT_CONFIG_ROOT "
                               "to the repository checkout"])
    p = Path(root).resolve()
    if not (p / cl.REGISTRY_REL).is_file():
        raise ResolutionError([f"not a configuration root ({cl.REGISTRY_REL} not found)"])
    return p


def default_output_dir(env: Mapping[str, str] | None = None) -> Path:
    env = os.environ if env is None else env
    if env.get("BILLIEBOT_RUNTIME_DIR"):
        return Path(env["BILLIEBOT_RUNTIME_DIR"])
    if env.get("XDG_RUNTIME_DIR"):
        return Path(env["XDG_RUNTIME_DIR"]) / "billiebot" / "config"
    return Path(tempfile.gettempdir()) / f"billiebot-config-{os.getuid()}"


def _sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _label(path: Path, root: Path, fallback: str) -> str:
    """A label for messages: repository-relative inside the root, otherwise a fixed name (no machine path)."""
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return fallback


def _load_layer(path: Path, kind: str, root: Path, errors: list[str]) -> cl.Layer | None:
    try:
        layer = cl.load_layer(path)
    except (OSError, ValueError) as exc:
        errors.append(f"{kind}: {str(exc).replace(str(path), _label(path, root, kind))}")
        return None
    layer.path = _label(path, root, kind)
    try:
        cl.check_layer_slot(layer, kind)
    except ValueError as exc:
        errors.append(str(exc))
        return None
    return layer


def _load_v2_file(owner_id: str, rel: str, root: Path, reg: dict[str, Any], errors: list[str], bases: dict[str, str]) -> dict[str, Any]:
    """Values of a V2 parameter file. Unknown keys, parameters of another owner, wrong units and
    invalid values are errors; every required parameter of the owner must be present."""
    out: dict[str, Any] = {}
    try:
        doc = strict_yaml.load(root / rel, rel)
    except ValueError as exc:
        errors.append(str(exc))
        return out
    if not isinstance(doc, dict):
        errors.append(f"{rel}: must be a mapping")
        return out
    for k in sorted(set(doc) - V2_FILE_KEYS):
        errors.append(f"{rel}: unknown key {k!r}")
    if doc.get("schema_version") != 1:
        errors.append(f"{rel}: schema_version must be 1")
    if doc.get("owner") != owner_id:
        errors.append(f"{rel}: owner must be {owner_id!r}, got {doc.get('owner')!r}")
    params = doc.get("parameters")
    if not isinstance(params, dict):
        errors.append(f"{rel}: `parameters` must be a mapping of parameter id -> {{value, unit}}")
        return out
    for pid, rec in params.items():
        spec = reg["parameters"].get(pid)
        if spec is None:
            errors.append(f"{rel}:{pid}: unknown parameter (not in the registry)")
            continue
        if spec["nominal"].get("owner") != owner_id:
            errors.append(f"{rel}:{pid}: parameter set by two owners (its registry owner is {spec['nominal'].get('owner')!r})")
            continue
        if not isinstance(rec, dict) or not {"value", "unit"} <= set(rec) <= {"value", "unit", "basis"}:
            errors.append(f"{rel}:{pid}: expected {{value: <number>, unit: {spec['unit']!r}}} and, where it has one, its `basis`")
            continue
        if "basis" in rec and not (isinstance(rec["basis"], str) and rec["basis"].strip()):
            errors.append(f"{rel}:{pid}: `basis` must name the evidence of the value")
            continue
        if rec["unit"] != spec["unit"]:
            errors.append(f"{rel}:{pid}: unit {rec['unit']!r} != registry unit {spec['unit']!r}")
            continue
        if (err := cl.check_value(spec, rec["value"])) is not None:
            errors.append(f"{rel}:{pid}: {err}")
            continue
        out[pid] = cl.normalize(spec, rec["value"])
        if "basis" in rec:
            bases[pid] = rec["basis"].strip()
    for pid, spec in reg["parameters"].items():
        if spec["nominal"].get("owner") == owner_id and spec.get("required") and pid not in out and pid not in params:
            errors.append(f"{rel}: required parameter {pid} is missing (no private defaults, V2-CFG-004)")
    return out


def _quaternion_xyzw(rpy: list[float]) -> list[float]:
    r, p, y = (a / 2.0 for a in rpy)
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return [sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy]


# ------------------------------------------------------------------------------- resolution
def resolve_configuration(inp: ResolverInputs) -> Resolution:
    root = Path(inp.config_root).resolve()
    now = inp.now or dt.datetime.now(dt.timezone.utc)
    errors: list[str] = []
    warnings: list[str] = []
    if inp.host_role not in HOST_ROLES:
        errors.append(f"host role {inp.host_role!r} is not one of {HOST_ROLES}")
    try:
        reg = cl.load_registry(root)
        policy = strict_yaml.load(root / reg["baseline_policy"], reg["baseline_policy"])
    except (OSError, ValueError) as exc:
        raise ResolutionError([str(exc)]) from None
    tag, anchor_commit = policy["anchor"]["tag"], policy["anchor"].get("commit")
    params = reg["parameters"]

    for issue in cl.check_ownership(root, reg):
        (errors if issue.level == "ERROR" else warnings).append(f"{issue.where}: {issue.msg}")

    # ---- layers
    accepted_path = inp.accepted
    if accepted_path is None and inp.use_default_paths and (root / DEFAULT_ACCEPTED_REL).exists():
        accepted_path = root / DEFAULT_ACCEPTED_REL
    accepted = _load_layer(accepted_path, "accepted_calibration", root, errors) if accepted_path else None
    override = None
    if inp.override:
        local = local_files.check_local_file(Path(inp.override), suffix=OVERRIDE_SUFFIX, what="temporary_override",
                                             label=_label(inp.override, root, "override"), config_root=root)
        if local:
            errors += local
        else:
            override = _load_layer(inp.override, "temporary_override", root, errors)
    for layer in (accepted, override):
        if layer is not None:
            for i in cl.validate_layer(layer, reg, tag, now):
                (errors if i.level == "ERROR" else warnings).append(f"{i.where}: {i.msg}")

    # ---- nominal owners
    owner_status: dict[str, dict[str, Any]] = {}
    owner_values: dict[str, Any] = {}
    bases: dict[str, str] = {}
    for oid, o in reg["owners"].items():
        fmt = o.get("format")
        if fmt == "site_configuration":
            continue
        p = root / o["file"]
        if fmt == "v2_parameter_file":
            if p.exists():
                owner_values.update(_load_v2_file(oid, o["file"], root, reg, errors, bases))
                owner_status[oid] = {"status": "ESTABLISHED", "file": o["file"], "sha256": _sha256_file(p)}
            elif o.get("status") == "implemented":
                errors.append(f"owner {oid}: {o['file']} is missing")
            else:
                owner_status[oid] = {"status": "NOT_ESTABLISHED", "file": o["file"], "reason": "owner file not yet implemented"}
        elif p.exists():
            owner_status[oid] = {"status": "ESTABLISHED", "file": o["file"], "sha256": _sha256_file(p)}
        else:
            errors.append(f"owner {oid}: {o['file']} is missing")

    # ---- site configuration
    site = None
    if inp.site:
        try:
            site = load_site(Path(inp.site), root, reg, inp.host_role)
        except SiteError as exc:
            errors += exc.errors
        except (OSError, ValueError) as exc:
            errors.append(f"site configuration: {str(exc).replace(str(inp.site), 'site')}")
        if site is not None and site.placeholders:
            warnings.append(f"site configuration contains placeholders (not qualified for missions): {site.placeholders}")

    if errors:  # invalid inputs are never merged
        raise ResolutionError(errors)

    # ---- per-parameter resolution
    effective: dict[str, dict[str, Any]] = {}
    expired_at_launch: list[str] = []
    active_overrides: dict[str, dict[str, Any]] = {}
    for pid, spec in params.items():
        nom = spec["nominal"]
        owner = nom.get("owner")
        rec: dict[str, Any] = {k: spec.get(k) for k in ("unit", "kind", "change_class", "motion_relevant", "register")}
        rec["owner"] = owner
        source: dict[str, Any] = {"owner": owner}
        if "file" in nom:
            source["file"] = nom["file"]
        for k in ("key", "keys", "pattern"):
            if k in nom:
                source[k] = nom[k]
        nominal = None
        try:
            nominal = cl.normalize(spec, cl.nominal_value(root, spec))
        except cl.NotEstablished:
            if owner == "site":
                nominal = site.budgets.get(pid) if site else None
                source["file"] = "site configuration"
            else:
                nominal = owner_values.get(pid)
                source["file"] = reg["owners"][owner]["file"]
        except (KeyError, ValueError, OSError) as exc:
            errors.append(f"{pid}: nominal value unreadable: {exc}")
        source["provenance"] = bases.get(pid) or nom.get("provenance", "")
        established = nominal is not None
        owner_established = (owner == "site" and site is not None) or owner_status.get(owner, {}).get("status") == "ESTABLISHED"
        if not established and spec.get("required") and owner_established:
            errors.append(f"{pid}: required parameter has no value from its owner {owner} (no private defaults)")
        base_value, base_layer, accepted_rec = nominal, "nominal", None
        acc = accepted.data["entries"].get(pid) if accepted else None
        if acc is not None and acc.get("value") is not None:
            base_value, base_layer = cl.normalize(spec, acc["value"]), "accepted_calibration"
            accepted_rec = {k: acc[k] for k in ("procedure", "measured_utc", "accepted_by", "accepted_utc", "evidence",
                                                "record_id", "uncertainty") if k in acc}
            for k in ("measured_utc", "accepted_utc"):
                if k in accepted_rec:
                    accepted_rec[k] = parse_timestamp(accepted_rec[k]).isoformat()
        value, layer, override_rec = base_value, base_layer, None
        ovr = override.data["entries"].get(pid) if override else None
        if ovr is not None and ovr.get("value") is not None:
            try:
                expires = parse_timestamp(ovr["expires_utc"])
            except (KeyError, ValueError):
                expires = None  # already reported by validate_layer
            if expires is not None and expires > now:
                value, layer = cl.normalize(spec, ovr["value"]), "temporary_override"
                override_rec = {"author": ovr["author"], "reason": ovr["reason"],
                                "created_utc": parse_timestamp(ovr["created_utc"]).isoformat(),
                                "expires_utc": expires.isoformat()}
                active_overrides[pid] = {"value": value, "unit": spec["unit"], **override_rec,
                                         "motion_relevant": bool(spec.get("motion_relevant"))}
            elif expires is not None:
                expired_at_launch.append(pid)
        rec.update({
            "status": "ESTABLISHED" if established else "NOT_ESTABLISHED",
            "value": value if established else None,
            "layer": layer if established else None,
            "nominal": nominal,
            "base_value": base_value if established else None,
            "base_layer": base_layer if established else None,
            "source": source,
            "accepted": accepted_rec,
            "override": override_rec,
        })
        effective[pid] = rec

    if errors:
        raise ResolutionError(errors)

    # ---- cross-parameter constraints and generated navigation limits
    values = {pid: r["value"] for pid, r in effective.items()}
    results = constraints.evaluate(values)
    nav = constraints.nav2_overlay(values)
    if nav is not None:
        results.append(constraints.check_navigation(nav, values))
    violated = [f"constraint {r.cid}: {r.detail} ({r.requirement})" for r in results if r.status == constraints.VIOLATED]
    if violated:
        raise ResolutionError(violated)

    # ---- calibration gates (metadata contract for functions that need an accepted value)
    gates = {}
    for fid, fn in reg.get("functions", {}).items():
        missing = [p for p in fn["requires_accepted"] if effective[p]["layer"] != "accepted_calibration"]
        gates[fid] = {"satisfied": not missing, "missing_accepted": missing, "requirements": fn.get("requirements", [])}
        if not missing:
            continue
        overridden = [p for p in missing if effective[p]["layer"] == "temporary_override"]
        if overridden:
            gates[fid]["note"] = f"temporary override in effect for {overridden}; an override is not an acceptance"

    # ---- identity
    schemas = {}
    for sp in (SITE_SCHEMA, pqr.SCHEMA_PATH, pqr.HISTORY_SCHEMA_PATH):
        schemas[strict_yaml.load(sp)["schema_id"]] = _sha256_file(sp)
    shared = {
        "registry": {"file": cl.REGISTRY_REL, "sha256": _sha256_file(root / cl.REGISTRY_REL)},
        "schemas": schemas,
        "cad_baseline": {"tag": tag, "commit": anchor_commit},
        "nominal_sources": owner_status,
        "accepted_calibration": ({"status": "ABSENT"} if accepted is None else
                                 {"status": "PRESENT", "sha256": _sha256_file(accepted_path),
                                  "baseline_tag": accepted.data.get("baseline_tag"),
                                  "parameters": sorted(accepted.data["entries"])}),
        "site": ({"status": "NOT_ESTABLISHED"} if site is None else
                 {"status": "ESTABLISHED", "site_id": site.site_id, "sha256": identity.digest(site.shared),
                  "maps": site.map_identities, "placeholders": site.placeholders}),
        "pqr_record": None,
        "values": {pid: {"status": r["status"], "value": r["base_value"], "layer": r["base_layer"], "accepted": r["accepted"]}
                   for pid, r in effective.items()},
        # Effective values after the active (unexpired) overrides: every registry parameter is a
        # robot-wide physical or engineering parameter, so hosts must agree on these (V2-CFG-004).
        "effective_values": {pid: r["value"] for pid, r in effective.items()},
    }
    pqr_path = inp.pqr
    if pqr_path is None and inp.use_default_paths and (root / pqr.DEFAULT_REL).exists():
        pqr_path = root / pqr.DEFAULT_REL
    shared["pqr_record"] = ({"status": "ABSENT"} if pqr_path is None or not Path(pqr_path).exists()
                            else {"status": "PRESENT", "sha256": _sha256_file(pqr_path),
                                  "history_sha256": _sha256_file(h) if (h := pqr.history_path(pqr_path)).is_file() else None})
    host = {
        "host_role": inp.host_role,
        "site_host": site.host if site else None,
        "override": ({"status": "ABSENT"} if override is None else
                     {"status": "PRESENT", "sha256": identity.digest(override.data), "active": active_overrides,
                      "expired_at_launch": sorted(expired_at_launch)}),
    }
    motion = {
        "cad_baseline": tag,
        "values": {pid: shared["values"][pid] for pid, r in effective.items() if r["motion_relevant"]},
    }
    ident = identity.build(shared, host, motion)
    motion_overrides = sorted(p for p, o in active_overrides.items() if o["motion_relevant"])
    battery_policy = _policy_status(effective, bases)
    qualification = pqr.evaluate(Path(pqr_path) if pqr_path else None, ident["motion_relevant_sha256"],
                                 motion_overrides, inp.firmware_identity,
                                 accepted_calibration_sha256=None if accepted is None else _sha256_file(accepted_path),
                                 calibration_gates=gates, policy_parameters=battery_policy,
                                 running_hardware=inp.hardware_identity,
                                 effective_signs=tuple(effective[x]["value"] for x in ("drive.motor_signs", "drive.encoder_signs")), now=now,
                                 calibration_accepted_utc=None if accepted is None else max(
                                     (r["accepted_utc"] for r in accepted.data["entries"].values()), key=parse_timestamp, default=None),
                                 overrides_created_utc=max((o["created_utc"] for o in active_overrides.values()), key=parse_timestamp, default=None))
    nav_status = "GENERATED" if nav is not None else "NOT_GENERATED: envelope not established"
    frames = {pid: r["value"] for pid, r in effective.items()
              if pid.startswith("frames.") and r["owner"] == "geometry" and r["layer"] != "nominal"}
    ident["status"] = {
        "override_active": bool(active_overrides),
        "motion_relevant_override_active": bool(motion_overrides),
        "motion_relevant_overrides": motion_overrides,
        "calibration_gates": gates,
        "constraints": {r.cid: r.as_dict() for r in results},
        "qualification": qualification,
        "battery_policy": {"state": battery_policy[0], "reason": battery_policy[1]},
        "firmware_identity": "PROVIDED" if inp.firmware_identity else "NOT_ESTABLISHED",
        # The deployment record itself (schema-validated {source_commit, build} per device, or null),
        # for the runtime identity (IF-ROS-26). Status only: not an identity input.
        "firmware_identity_record": inp.firmware_identity,
        "hardware_identity_record": inp.hardware_identity,
        "site": (None if site is None else {"secrets": site.secrets_status,
                                            "qualified_for_missions": site.qualified_for_missions}),
        "outputs": {"nav2_overlay": nav_status, "description": "CALIBRATED_FRAMES" if frames else "NOMINAL"},
        "warnings": warnings,
    }

    # ---- ROS overlays
    sha, msha = ident["configuration_sha256"], ident["motion_relevant_sha256"]
    common = {"configuration_identity": sha, "configuration_motion_identity": msha,
              "configuration_override_active": bool(active_overrides)}
    overlays: dict[str, dict[str, Any]] = {"all_nodes": {"/**": {"ros__parameters": dict(common)}}}
    for pid, spec in params.items():
        for t in spec.get("ros_parameters", []):
            if effective[pid]["status"] != "ESTABLISHED":
                continue
            node = overlays.setdefault(t["node"], {t["node"]: {"ros__parameters": dict(common)}})
            node[t["node"]]["ros__parameters"][t["name"]] = effective[pid]["value"]
    return Resolution(effective, ident, overlays, nav, frames, warnings, root)


def _policy_status(effective: dict[str, dict[str, Any]], bases: dict[str, str]) -> tuple[str, str]:
    """Whether the battery policy (P-PWR-05 to -08) is resolved: every value of it, and for each threshold its AN-07
    derivation with the evidence of the inputs. Unresolved is a legitimate state of the configuration: monitoring only.
    An inconsistent policy never gets here; it violates a constraint and fails the resolution."""
    unset = [p for p in constraints.POLICY_NEEDS if effective[p]["status"] != "ESTABLISHED"]
    if unset:
        return pqr.NOT_ESTABLISHED, f"battery policy unresolved (AN-07): no value for {unset}"
    unfounded = [p for p in constraints.POLICY_NEEDS if p not in bases]
    if unfounded:
        return pqr.NOT_ESTABLISHED, f"battery policy unresolved (AN-07): no evidence stated (`basis`) for {unfounded}"
    return pqr.SATISFIED, ""


# ---------------------------------------------------------------------------------- outputs
def _file_id(p: Path) -> tuple[int, int] | None:
    try:
        st = os.stat(p)
    except (OSError, ValueError):
        return None
    return st.st_dev, st.st_ino


def _contains(container: Path, path: Path) -> bool:
    """`path` is `container` or lies below it: lexically, after resolution, or by the file identity of
    any existing ancestor, so that `..`, symbolic links and case-insensitive aliases do not hide it."""
    c_abs, p_abs = Path(os.path.abspath(container)), Path(os.path.abspath(path))
    if c_abs == p_abs or c_abs in p_abs.parents:
        return True
    c_res, p_res = container.resolve(), p_abs.resolve()
    if c_res == p_res or c_res in p_res.parents:
        return True
    cid = _file_id(container)
    return cid is not None and any(_file_id(q) == cid for q in (p_abs, *p_abs.parents, p_res, *p_res.parents))


def _protection(config_root: Path | None, inputs: tuple[Path | None, ...]) -> tuple[Path, ...]:
    """Paths that output handling must never touch: the root, each input and, for a site file, its
    directory (the secrets file lies beside it)."""
    out: list[Path] = [Path(config_root)] if config_root is not None else []
    for p in inputs:
        if p is not None:
            out.append(Path(p))
    return tuple(out)


def _site_protection(site: Path | None) -> tuple[Path | None, ...]:
    return (Path(site), Path(os.path.abspath(site)).parent) if site is not None else ()


def _history_protection(pqr_file: Path | None) -> tuple[Path, ...]:
    return (pqr.history_path(pqr_file),) if pqr_file is not None else ()


def check_output_dir(output_dir: Path, config_root: Path | None, protected: tuple[Path, ...] = ()) -> Path:
    """The output-directory safety contract (module docstring). Returns <output_dir>/effective
    (resolved) when it is absent or may be replaced or removed; raises ResolutionError otherwise.
    Reads only; never modifies anything."""
    out = Path(output_dir)
    try:
        out_res = out.resolve()
    except (OSError, RuntimeError) as exc:
        raise ResolutionError([f"output directory cannot be resolved ({type(exc).__name__})"]) from None
    final, label = out_res / OUTPUT_SUBDIR, f"output {OUTPUT_SUBDIR}/"
    if config_root is not None:
        root = Path(config_root)
        if _contains(root, out) or _contains(root, final):
            raise ResolutionError(["the output directory must lie outside the configuration root (outputs are never tracked)"])
        if _contains(out / OUTPUT_SUBDIR, root) or _contains(final, root):
            raise ResolutionError([f"the configuration root lies inside the {label} directory"])
    if out_res.exists() and not out_res.is_dir():
        raise ResolutionError(["the output directory is not a directory"])
    if not os.path.lexists(final):
        return final
    refuse = f"{label} not replaced or removed: "
    if final.is_symlink() or not final.is_dir():
        raise ResolutionError([refuse + "it is a symbolic link or not a directory"])
    marker = final / GENERATED_MARKER
    try:
        manifest = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() and not marker.is_symlink() else None
    except (OSError, ValueError):
        manifest = None
    if not (isinstance(manifest, dict) and manifest.get("generator") == GENERATOR and isinstance(manifest.get("files"), list)
            and all(isinstance(f, str) for f in manifest["files"])):
        raise ResolutionError([refuse + "it was not generated by the resolver (no valid marker); remove it by hand "
                               "after checking its contents"])
    listed = set(manifest["files"]) | {GENERATED_MARKER}
    dirs = {q.as_posix() for f in listed for q in Path(f).parents}
    ids = {i for i in (_file_id(p) for p in _protection(config_root, tuple(protected))) if i is not None}
    if _file_id(final) in ids:
        raise ResolutionError([refuse + "it is the configuration root or an input"])
    stack = [final]
    while stack:
        d = stack.pop()
        with os.scandir(d) as it:
            for e in it:
                rel = Path(e.path).relative_to(final).as_posix()
                if e.is_symlink():
                    raise ResolutionError([refuse + f"it contains a symbolic link ({rel})"])
                st = e.stat(follow_symlinks=False)
                if (st.st_dev, st.st_ino) in ids:
                    raise ResolutionError([refuse + f"it contains a configuration input or the configuration root ({rel})"])
                if e.is_dir(follow_symlinks=False) and rel in dirs:
                    stack.append(Path(e.path))
                elif not (e.is_file(follow_symlinks=False) and rel in listed):
                    raise ResolutionError([refuse + f"it contains {rel}, which the resolver did not generate"])
    return final


def clear_outputs(output_dir: Path, config_root: Path | None = None, keep: tuple[Path | None, ...] = ()) -> None:
    """Remove previous generated outputs so that nothing stale survives a failed resolution. Raises
    ResolutionError, removing nothing, when `check_output_dir` refuses (`keep`: the inputs)."""
    final = check_output_dir(output_dir, config_root, tuple(k for k in keep if k is not None))
    if os.path.lexists(final):
        shutil.rmtree(final)


def _dump_yaml(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(doc, sort_keys=True, default_flow_style=False, allow_unicode=True), encoding="utf-8")


def write_outputs(res: Resolution, output_dir: Path, protected: tuple[Path, ...] = ()) -> Path:
    """Write all outputs into a fresh directory and swap it in. Returns <output_dir>/effective.
    The existing directory is replaced only when `check_output_dir` allows it (`protected`: the inputs)."""
    final = check_output_dir(output_dir, res.config_root, protected)
    out = final.parent
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".effective-", dir=out))
    old = out / f".effective-old-{uuid.uuid4().hex}"
    try:
        _dump_yaml(tmp / "effective_config.yaml", {
            "format": "billiebot.effective_configuration/1",
            "configuration_sha256": res.identity["configuration_sha256"],
            "parameters": res.effective,
        })
        (tmp / identity.IDENTITY_FILE).write_text(json.dumps(res.identity, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                                                  encoding="utf-8")
        for name, doc in res.ros_overlays.items():
            _dump_yaml(tmp / "ros" / f"{name}.yaml", doc)
        if res.nav2_overlay is not None:
            _dump_yaml(tmp / "nav2_overlay.yaml", res.nav2_overlay)
        args: dict[str, Any] = {}
        if res.description_frames:
            geom = strict_yaml.load(res.config_root / cl.GEOMETRY_REL, cl.GEOMETRY_REL)
            for pid, rpy in res.description_frames.items():
                frame = geom["frames"][pid.split(".")[1]]
                frame["rpy"] = list(rpy)
                if "quaternion_xyzw" in frame:
                    frame["quaternion_xyzw"] = _quaternion_xyzw(rpy)
            _dump_yaml(tmp / "description" / "geometry.effective.yaml", geom)
            args["geometry_file"] = str(final / "description" / "geometry.effective.yaml")
        _dump_yaml(tmp / "description_args.yaml", args)
        files = sorted(p.relative_to(tmp).as_posix() for p in tmp.rglob("*") if p.is_file())
        (tmp / GENERATED_MARKER).write_text(json.dumps({
            "generator": GENERATOR, "note": "generated outputs; removed or replaced only by the resolver",
            "files": files}, indent=2) + "\n", encoding="utf-8")
        check_output_dir(output_dir, res.config_root, protected)  # again, immediately before the swap
        if os.path.lexists(final):
            final.rename(old)
        tmp.rename(final)
        if old.exists():
            shutil.rmtree(old)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        if old.exists() and not os.path.lexists(final):
            try:  # restore the checked, previously generated directory; the caller then removes it
                old.rename(final)
            except OSError:
                pass
        raise
    return final


def _input_protection(inp: ResolverInputs) -> tuple[Path, ...]:
    paths = (inp.accepted, inp.override, *_site_protection(inp.site), inp.pqr, *_history_protection(inp.pqr), *inp.protected)
    return tuple(Path(p) for p in paths if p is not None)


def _clear_after_failure(output_dir: Path, config_root: Path | None, protected: tuple[Path, ...],
                         exc: BaseException) -> None:
    """Remove stale outputs after a failure. When removal is refused, the failure is reported with the
    reason; the preserved directory is not returned to anyone, so no node starts from it."""
    try:
        clear_outputs(output_dir, config_root, protected)
    except ResolutionError as refusal:
        extra = [f"stale outputs preserved, not removed: {e}" for e in refusal.errors
                 if isinstance(exc, ResolutionError) and e not in exc.errors]
        if extra:
            raise ResolutionError(exc.errors + extra) from exc


def resolve_and_write(inp: ResolverInputs, output_dir: Path) -> tuple[Resolution, Path]:
    protected = _input_protection(inp)
    try:
        res = resolve_configuration(inp)
        return res, write_outputs(res, output_dir, protected)
    except BaseException as exc:
        _clear_after_failure(output_dir, inp.config_root, protected, exc)
        raise


# ---------------------------------------------------------------- input selection (CLI and launch)
def _option(options: Mapping[str, Any], env: Mapping[str, str], name: str) -> str | None:
    """Explicit non-empty value, else the documented environment default, else None."""
    v = options.get(name)
    if v is not None and str(v) != "":
        return str(v)
    var = ENVIRONMENT.get(name)
    if var and env.get(var):
        return env[var]
    return None


def select_output_dir(options: Mapping[str, Any], env: Mapping[str, str] | None = None) -> Path:
    env = os.environ if env is None else env
    v = options.get("output_dir")
    return Path(str(v)) if v is not None and str(v) != "" else default_output_dir(env)


def select_inputs(options: Mapping[str, Any], env: Mapping[str, str] | None = None,
                  now: dt.datetime | None = None) -> ResolverInputs:
    """The one input contract of the command line and the launch helper (see the module docstring)."""
    env = os.environ if env is None else env
    unknown = sorted(set(options) - set(INPUT_OPTIONS))
    if unknown:
        raise ResolutionError([f"unknown resolver inputs {unknown}"])
    root = find_config_root(_option(options, env, "config_root"), env)
    errors: list[str] = []
    role = _option(options, env, "host_role") or "development"
    if role not in HOST_ROLES:
        errors.append(f"host role {role!r} is not one of {HOST_ROLES}")

    def optional(name: str, default_rel: str | None = None) -> Path | None:
        v = _option(options, env, name)
        if v == ABSENT:
            return None
        if v is not None:
            return Path(v)
        if default_rel is not None and (root / default_rel).exists():
            return root / default_rel
        return None

    accepted = optional("accepted", DEFAULT_ACCEPTED_REL)
    override = optional("override")
    site = optional("site")
    pqr_path = optional("pqr", pqr.DEFAULT_REL)
    for name, p in (("accepted calibration", accepted), ("temporary override", override), ("site configuration", site)):
        if p is not None and not p.is_file():
            errors.append(f"{name}: {_label(p, root, name)} not found")
    firmware = hardware = None
    fw_path = optional("firmware_identity")
    if fw_path is not None:
        try:
            firmware, hardware = pqr.load_firmware_identity(fw_path), pqr.load_hardware_identity(fw_path)
        except (OSError, ValueError) as exc:
            errors.append(f"firmware identity: {str(exc).replace(str(fw_path), 'firmware identity')}")
    if errors:
        raise ResolutionError(errors)
    return ResolverInputs(root, role, accepted, override, site, pqr_path, firmware, hardware, now, use_default_paths=False,
                          protected=(fw_path,) if fw_path is not None else ())


def _selection_protection(options: Mapping[str, Any], env: Mapping[str, str]) -> tuple[Path | None, tuple[Path, ...]]:
    """The configuration root and inputs as named by the options and environment, before (and
    whether or not) their selection succeeds, so that a selection failure keeps their protection."""
    def named(name: str) -> Path | None:
        try:
            v = _option(options, env, name)
        except Exception:  # noqa: BLE001 - an unusable value names nothing to protect
            return None
        return Path(v) if v and v != ABSENT else None

    root = named("config_root")
    if root is not None and not (root / cl.REGISTRY_REL).is_file():
        root = None  # not a configuration root (find_config_root's criterion): nothing of it to protect
    inputs = (named("accepted"), named("override"), *_site_protection(named("site")), named("pqr"), *_history_protection(named("pqr")),
              named("firmware_identity"))
    return root, tuple(p for p in inputs if p is not None)


def run(options: Mapping[str, Any], env: Mapping[str, str] | None = None,
        now: dt.datetime | None = None) -> tuple[Resolution, Path]:
    """Select the inputs, resolve and write. Any failure, including one in the input selection,
    removes the generated outputs before it is raised, under the same output-directory safety
    contract, with the root and inputs as named by the options and environment."""
    env = os.environ if env is None else env
    out = select_output_dir(options, env)
    root, named = _selection_protection(options, env)
    try:
        inp = select_inputs(options, env, now)
    except BaseException as exc:
        _clear_after_failure(out, root, named, exc)
        raise
    inp.protected = tuple(inp.protected) + named
    return resolve_and_write(inp, out)


# -------------------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="resolve_config", description="BillieBot launch-time configuration resolver (SW §26.4). An explicit "
        f"value wins over its environment default; {ABSENT!r} states that an optional input is absent.")
    ap.add_argument("--config-root", help="repository checkout (default: $BILLIEBOT_CONFIG_ROOT)")
    ap.add_argument("--output-dir", help="untracked runtime directory (default: $BILLIEBOT_RUNTIME_DIR, "
                                         "$XDG_RUNTIME_DIR/billiebot/config or a per-user temporary directory)")
    ap.add_argument("--host-role", help=f"one of {', '.join(HOST_ROLES)} (default: $BILLIEBOT_HOST_ROLE, else development)")
    ap.add_argument("--accepted", help=f"accepted calibration (default: {DEFAULT_ACCEPTED_REL} if present)")
    ap.add_argument("--override", help="local temporary override (default: $BILLIEBOT_CALIBRATION_OVERRIDE)")
    ap.add_argument("--site", help="site configuration (default: $BILLIEBOT_SITE_CONFIG)")
    ap.add_argument("--pqr", help=f"physical qualification record (default: {pqr.DEFAULT_REL} if present)")
    ap.add_argument("--firmware-identity", help="deployment record of the flashed firmware (YAML); absent = not established")
    a = ap.parse_args(argv)
    try:
        res, final = run({k: getattr(a, k) for k in INPUT_OPTIONS})
    except ResolutionError as exc:
        print(f"FLT-CFG {exc}", file=sys.stderr)
        return 2
    st = res.identity["status"]
    for w in res.warnings:
        print(f"WARNING {w}", file=sys.stderr)
    print(f"configuration_sha256   {res.identity['configuration_sha256']}")
    print(f"shared_sha256          {res.identity['shared_sha256']}")
    print(f"host_sha256            {res.identity['host_sha256']}")
    print(f"motion_relevant_sha256 {res.identity['motion_relevant_sha256']}")
    print(f"snapshot_sha256        {identity.snapshot_digest(res.identity)} (complete snapshot, status included)")
    print(f"override_active        {st['override_active']} (motion-relevant: {st['motion_relevant_override_active']})")
    q = st["qualification"]
    print(f"qualification          {q['record_status']}; record-level C6 only: manual {q['manual_authorized']}, "
          f"mission {q['mission_authorized']}")
    for fid, g in st["calibration_gates"].items():
        print(f"gate {fid:32} {'SATISFIED' if g['satisfied'] else 'INHIBITED (no accepted ' + ', '.join(g['missing_accepted']) + ')'}")
    print(f"outputs                {final}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
