"""Writers for the machine-readable catalogs and the human-readable reports.

All files except ``cad_metadata.yaml`` (timestamp, commit) are deterministic for identical inputs.
Unresolved values are written as empty cells / null, never as zero.
"""

from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import io
import os
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import yaml

from . import CONFIG_SCHEMA_VERSION, EXTRACTOR_NAME, GEOMETRY_SCHEMA_VERSION, __version__
from .compare import DiffRow
from .config import CONFIG_FILES, git_commit, rel_path
from .extraction import Extraction
from .validation import STATUS_ORDER, Check, summarize

EXTRINSICS_COLUMNS = [
    "component", "onshape_connector_name", "onshape_feature_id", "occurrence_path", "ros_frame", "parent_frame", "required",
    "x_mm", "y_mm", "z_mm", "roll_deg", "pitch_deg", "yaw_deg", "qx", "qy", "qz", "qw",
    "x_base_mm", "y_base_mm", "z_base_mm", "orientation_policy", "owner_rigid", "urdf_use", "source", "status", "notes",
]
COMPONENT_COLUMNS = [
    "component", "instance_name", "occurrence_path", "link", "category", "length_mm", "width_mm", "height_mm", "diameter_mm",
    "radius_mm", "volume_mm3", "mass_kg", "material", "density_kg_m3", "density_source", "mass_source", "com_inertia_basis",
    "confidence", "base_extent_x_mm", "base_extent_y_mm", "base_extent_z_mm", "base_center_x_mm", "base_center_y_mm",
    "base_center_z_mm", "geometry_source", "status", "notes",
]
INVENTORY_COLUMNS = ["connector", "feature_id", "classification", "ros_frame", "defined_in", "owner_occurrence", "owner_rigid",
                     "suppressed", "x_global_mm", "y_global_mm", "z_global_mm", "error"]
SENSOR_COLUMNS = ["component", "parameter", "value", "unit", "source", "scope", "status", "notes"]
DIFF_COLUMNS = ["component", "parameter", "unit", "existing_value", "cad_value", "absolute_difference", "relative_difference",
                "source_file", "target", "proposed_action", "severity", "review_required", "notes"]


def _f(value: Any, nd: int) -> str:
    if value is None:
        return ""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not np.isfinite(v):
        return ""
    out = f"{v:.{nd}f}"
    return "0." + "0" * nd if out.startswith("-") and float(out) == 0 else out


def _csv(path: Path, columns: list[str], rows: Iterable[dict[str, Any]]) -> None:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in columns})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(buf.getvalue(), encoding="utf-8")


def _yaml(path: Path, data: Any, header: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + yaml.safe_dump(data, sort_keys=False, default_flow_style=None, width=120), encoding="utf-8")


def timestamp_utc() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    when = _dt.datetime.fromtimestamp(int(epoch), _dt.timezone.utc) if epoch else _dt.datetime.now(_dt.timezone.utc)
    return when.replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------------------------


def extrinsics_rows(ex: Extraction) -> list[dict[str, Any]]:
    rows = []
    for spec in ex.config.frames:
        res = ex.frames.get(spec.key)
        rec = res.connector if res else None
        pose = res.pose if res else None
        base = res.pose_base if res else None
        notes = list(res.notes if res else [])
        if spec.notes:
            notes.append(spec.notes)
        rows.append({
            "component": spec.component, "onshape_connector_name": spec.connector,
            "onshape_feature_id": rec.feature_id if rec else "", "occurrence_path": rec.owner_label if rec else "",
            "ros_frame": spec.ros_frame or "", "parent_frame": spec.parent or "", "required": "yes" if spec.required else "no",
            "x_mm": _f(pose.xyz_mm[0], 4) if pose else "", "y_mm": _f(pose.xyz_mm[1], 4) if pose else "",
            "z_mm": _f(pose.xyz_mm[2], 4) if pose else "",
            "roll_deg": _f(pose.rpy_deg[0], 5) if pose else "", "pitch_deg": _f(pose.rpy_deg[1], 5) if pose else "",
            "yaw_deg": _f(pose.rpy_deg[2], 5) if pose else "",
            "qx": _f(pose.quaternion_xyzw[0], 9) if pose else "", "qy": _f(pose.quaternion_xyzw[1], 9) if pose else "",
            "qz": _f(pose.quaternion_xyzw[2], 9) if pose else "", "qw": _f(pose.quaternion_xyzw[3], 9) if pose else "",
            "x_base_mm": _f(base.xyz_mm[0], 4) if base else "", "y_base_mm": _f(base.xyz_mm[1], 4) if base else "",
            "z_base_mm": _f(base.xyz_mm[2], 4) if base else "",
            "orientation_policy": spec.orientation_policy,
            "owner_rigid": "" if (res is None or res.owner_rigid is None) else ("yes" if res.owner_rigid else "no"),
            "urdf_use": spec.urdf, "source": (res.source if res and (pose or res.status.startswith("derived")) else ""),
            "status": res.status if res else "", "notes": " | ".join(notes),
        })
    return rows


def component_rows(ex: Extraction) -> list[dict[str, Any]]:
    rows = []
    for rec in sorted(ex.components, key=lambda r: (r.link, r.label, r.occurrence.name_path)):
        dims = rec.dims_part_frame_m
        ext = rec.extent_base_m
        center = None if ext is None else (rec.extent_base_min + rec.extent_base_max) / 2.0
        cyl = rec.cylinder
        notes = list(rec.notes)
        if dims is not None:
            notes.insert(0, "length/width/height = part-frame bounding box (intrinsic only if modelled axis-aligned)")
        rows.append({
            "component": rec.label, "instance_name": rec.occurrence.instance.name, "occurrence_path": rec.occurrence.name_path,
            "link": rec.link, "category": rec.category,
            "length_mm": _f(dims[0] * 1000, 3) if dims is not None else "", "width_mm": _f(dims[1] * 1000, 3) if dims is not None else "",
            "height_mm": _f(dims[2] * 1000, 3) if dims is not None else "",
            "diameter_mm": _f(cyl.radius_m * 2000, 3) if cyl else "", "radius_mm": _f(cyl.radius_m * 1000, 3) if cyl else "",
            "volume_mm3": _f(rec.volume_m3 * 1e9, 1) if rec.volume_m3 is not None else "",
            "mass_kg": _f(rec.mass_kg, 6) if rec.mass_kg is not None else "", "material": rec.material or "",
            "density_kg_m3": _f(rec.density_kg_m3, 1) if rec.density_kg_m3 is not None else "", "density_source": rec.density_source,
            "mass_source": rec.mass_source, "com_inertia_basis": rec.com_inertia_basis, "confidence": rec.confidence,
            "base_extent_x_mm": _f(ext[0] * 1000, 3) if ext is not None else "", "base_extent_y_mm": _f(ext[1] * 1000, 3) if ext is not None else "",
            "base_extent_z_mm": _f(ext[2] * 1000, 3) if ext is not None else "",
            "base_center_x_mm": _f(center[0] * 1000, 3) if center is not None else "",
            "base_center_y_mm": _f(center[1] * 1000, 3) if center is not None else "",
            "base_center_z_mm": _f(center[2] * 1000, 3) if center is not None else "",
            "geometry_source": rec.geometry_source, "status": rec.status, "notes": " | ".join(notes),
        })
    return rows


def inventory_rows(ex: Extraction) -> list[dict[str, Any]]:
    rows = []
    for row in ex.inventory:
        rec = row.connector
        t = rec.T_global[:3, 3] * 1000 if rec.T_global is not None else None
        rows.append({
            "connector": rec.name, "feature_id": rec.feature_id, "classification": row.classification, "ros_frame": row.ros_frame or "",
            "defined_in": rec.defined_in, "owner_occurrence": rec.owner_label,
            "owner_rigid": "yes" if row.owner_rigid else "no", "suppressed": "yes" if rec.suppressed else "no",
            "x_global_mm": _f(t[0], 4) if t is not None else "", "y_global_mm": _f(t[1], 4) if t is not None else "",
            "z_global_mm": _f(t[2], 4) if t is not None else "", "error": rec.error or "",
        })
    return rows


def sensor_rows(ex: Extraction) -> list[dict[str, Any]]:
    return [{"component": r.component, "parameter": r.parameter, "value": "" if r.value is None else r.value, "unit": r.unit,
             "source": r.source, "scope": r.scope, "status": r.status, "notes": r.notes} for r in ex.sensor_params]


def diff_rows(rows: list[DiffRow]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        out.append({
            "component": r.component, "parameter": r.parameter, "unit": r.unit,
            "existing_value": "" if r.existing_value is None else r.existing_value, "cad_value": "" if r.cad_value is None else r.cad_value,
            "absolute_difference": "" if r.absolute_difference is None else r.absolute_difference,
            "relative_difference": "" if r.relative_difference is None else _f(r.relative_difference, 6),
            "source_file": r.source_file, "target": r.target, "proposed_action": r.proposed_action, "severity": r.severity,
            "review_required": "yes" if r.review_required else "no", "notes": r.notes,
        })
    return out


def mass_document(ex: Extraction) -> dict[str, Any]:
    ms = ex.mass
    if ms is None:
        return {"status": "not computed"}

    def inertia(m):
        return {"ixx": _rf(m[0, 0], 9), "ixy": _rf(m[0, 1], 9), "ixz": _rf(m[0, 2], 9), "iyy": _rf(m[1, 1], 9), "iyz": _rf(m[1, 2], 9), "izz": _rf(m[2, 2], 9)}

    parts = []
    from .mass import transform_body
    for rec in sorted(ex.components, key=lambda r: r.occurrence.name_path):
        entry: dict[str, Any] = {"occurrence": rec.occurrence.name_path, "link": rec.link, "mass_source": rec.mass_source,
                                 "confidence": rec.confidence, "material": rec.material}
        if rec.mass_kg and rec.centroid_local is not None and rec.inertia_local is not None and rec.T_base is not None:
            body = transform_body(rec.mass_kg, rec.centroid_local, rec.inertia_local, rec.T_base)
            entry.update({"mass": _rf(rec.mass_kg, 6), "com_base_link": [_rf(v, 6) for v in body.com],
                          "inertia_about_com_base_axes": inertia(body.inertia), "com_inertia_basis": rec.com_inertia_basis})
        else:
            entry.update({"mass": None, "com_base_link": None, "inertia_about_com_base_axes": None})
        parts.append(entry)
    asm = ms.onshape_assembly
    return {
        "schema_version": GEOMETRY_SCHEMA_VERSION,
        "units": {"mass": "kg", "length": "m", "inertia": "kg m^2"},
        "complete": ms.complete,
        "notes": [
            "Mass sources are taken from Onshape metadata (Mass.useOverride / material). 'explicit_override' means a user override; "
            "its origin (measured, datasheet or estimate) is not recorded in CAD and is therefore not claimed.",
            "COM/inertia of overridden parts without material assume uniform density over the CAD geometry.",
            "Supplemental (omitted hardware) items with null mass are reported, never assumed zero.",
        ],
        "total_cad": {"mass": _rf(ms.total_cad.mass, 6), "com_base_link": [_rf(v, 6) for v in ms.total_cad.com], "inertia_about_com": inertia(ms.total_cad.inertia)},
        "onshape_assembly_endpoint": None if asm is None else {
            "mass": _rf(asm.mass, 6), "com_base_link": [_rf(v, 6) for v in asm.com], "inertia_about_com": inertia(asm.inertia),
            "mass_missing_count": ms.onshape_assembly_missing_count},
        "links": {name: {"mass": _rf(lm.body.mass, 6), "com_link_frame": [_rf(v, 6) for v in lm.body.com],
                         "inertia_about_com_link_axes": inertia(lm.body.inertia), "parts": lm.parts, "missing_parts": lm.missing_parts,
                         "supplemental": lm.supplemental, "complete": lm.complete} for name, lm in sorted(ms.links.items())},
        "parts_missing_mass": ms.missing_parts,
        "supplemental_defined": [str(i.get("name")) for i in ms.supplemental_defined],
        "supplemental_undefined": [str(i.get("name")) for i in ms.supplemental_undefined],
        "supplemental_accepted_omissions": [str(i.get("name")) for i in ms.supplemental_accepted],
        "supplemental_excluded": [str(i.get("name")) for i in ms.supplemental_excluded],
        "allocation": allocation_rows(ex),
        "parts": parts,
    }


def allocation_rows(ex: Extraction) -> list[dict[str, Any]]:
    """Component -> URDF rigid body allocation table (D-5.2)."""
    rows = []
    for rec in sorted(ex.components, key=lambda r: (r.link, r.label, r.occurrence.name_path)):
        rows.append({"component": rec.label, "occurrence": rec.occurrence.name_path, "part_name": rec.part_name,
                     "urdf_link": rec.link, "mass_kg": None if rec.mass_kg is None else _rf(rec.mass_kg, 6),
                     "mass_source": rec.mass_source, "category": rec.category, "com_inertia_basis": rec.com_inertia_basis})
    return rows


def write_sensor_visibility(results, path: Path, repo_root: Path) -> str:
    from .occlusion import summary_rows

    _yaml(path, {"schema_version": 1, "method": "geometric ray casting from each sensor origin (see occlusion.py)",
                 "sensors": summary_rows(results)}, "# GENERATED by tools/onshape. Sensor self-occlusion analysis of the candidate.\n")
    return rel_path(path, repo_root)


VERSION_DIFF_COLUMNS = ["category", "item", "quantity", "previous", "current", "difference", "classification", "notes"]


def write_version_diff(rows, path: Path, repo_root: Path) -> str:
    _csv(path, VERSION_DIFF_COLUMNS, [{"category": r.category, "item": r.item, "quantity": r.quantity, "previous": r.previous,
                                       "current": r.current, "difference": r.difference, "classification": r.classification,
                                       "notes": r.notes} for r in rows])
    return rel_path(path, repo_root)


def _rf(v: float, nd: int) -> float:
    out = round(float(v), nd)
    return 0.0 if out == 0 else out


def metadata_document(ex: Extraction, outputs: dict[str, str]) -> dict[str, Any]:
    ref = ex.config.ref
    v = ex.raw.version_info or {}
    cfg_hashes = {}
    for name in CONFIG_FILES.values():
        path = ex.config.config_dir / name
        cfg_hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    endpoints = {}
    for rec in ex.raw.records:
        key = rec.path
        endpoints.setdefault(key, {"source": rec.source, "fetched_at_utc": rec.fetched_at})
    warnings = list(ex.problems)
    for res in ex.frames.values():
        if res.spec.required and not res.resolved:
            warnings.append(f"required frame {res.spec.connector} -> {res.spec.ros_frame}: {res.status}")
    return {
        "schema_version": GEOMETRY_SCHEMA_VERSION,
        "onshape": {"base_url": ref.base_url, "document_id": ref.document_id, "reference_type": ref.wvm, "version_id": ref.wvm_id,
                    "element_id": ref.element_id, "source_url": ref.url, "assembly_name": ex.config.assembly["onshape"].get("assembly_name"),
                    "version_name": v.get("name"), "version_created_at": v.get("createdAt"), "version_microversion": v.get("microversion"),
                    "api_version": ex.raw.api_version},
        "extraction": {"timestamp_utc": timestamp_utc(), "extractor": EXTRACTOR_NAME, "extractor_version": __version__,
                       "config_schema_version": CONFIG_SCHEMA_VERSION, "geometry_schema_version": GEOMETRY_SCHEMA_VERSION,
                       "data_source": "live API" if ex.raw.online else "local cache of immutable-version responses",
                       "config_sha256": cfg_hashes},
        "repository": git_commit(ex.config.repo_root),
        "conventions": {"global_frame": "Onshape assembly origin, intended to coincide with base_link",
                        "base_frame": "base_link: driven-axle midpoint at axle height; x forward, y left, z up (REP-103)",
                        "transform_notation": "T_A_B maps B coordinates into A; T_parent_child = inv(T_G_parent) @ T_G_child",
                        "rpy": "URDF fixed-axis: R = Rz(yaw) Ry(pitch) Rx(roll)", "quaternion": "ROS xyzw, w >= 0",
                        "units": {"translation_catalog": "mm", "translation_yaml": "m", "angle_catalog": "deg", "angle_yaml": "rad",
                                  "mass": "kg", "onshape_api": "m, kg, row-major 4x4 occurrence transforms"}},
        "endpoints": endpoints,
        "outputs": outputs,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------------------------


def _md_table(headers: list[str], rows: list[list[Any]]) -> str:
    def cell(v: Any) -> str:
        return str("" if v is None else v).replace("|", "\\|").replace("\n", " ")
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(cell(v) for v in r) + " |" for r in rows]
    return "\n".join(lines)


def validation_report(ex: Extraction, checks: list[Check], ready: bool, blocking: list[str], meta: dict[str, Any]) -> str:
    counts = summarize(checks)
    o = meta["onshape"]
    lines = [
        "# BillieBot CAD Geometry Validation Report",
        "",
        "> Generated by `billiebot-onshape validate` - do not edit by hand. Regenerate after any CAD or configuration change.",
        "",
        f"**Onshape baseline:** {o['assembly_name']} - version *{o['version_name']}* (`{o['version_id']}`), element `{o['element_id']}`  ",
        f"**Source URL:** {o['source_url']}  ",
        f"**Extraction:** {meta['extraction']['timestamp_utc']} via {meta['extraction']['data_source']}; extractor {meta['extraction']['extractor_version']}; "
        f"repository commit `{(meta['repository'].get('commit') or 'unknown')[:12]}`  ",
        "",
        "## Summary",
        "",
        _md_table(["Status", "Count"], [[s, counts.get(s, 0)] for s in STATUS_ORDER]),
        "",
        f"**Integration readiness: {'READY for review' if ready else 'NOT READY'}**" + ("" if ready else " - blocking issues:"),
        "",
    ]
    lines += [f"- {b}" for b in blocking]
    lines += ["", "Status meanings: PASS = evaluated and within tolerance; WARN = evaluated, needs review; FAIL = evaluated and out of "
              "tolerance or missing required data; NOT TESTED = not evaluated in this run (never implies success); NOT APPLICABLE = "
              "the check does not apply.", ""]
    categories: list[str] = []
    for chk in checks:
        if chk.category not in categories:
            categories.append(chk.category)
    for cat in categories:
        lines += [f"## {cat}", "", _md_table(["ID", "Check", "Status", "Detail"],
                                              [[c.id, c.title, f"**{c.status}**" if c.status in ("FAIL", "WARN") else c.status, c.detail]
                                               for c in checks if c.category == cat]), ""]
    lines += ["## Discovered components", "",
              _md_table(["Occurrence", "Link", "Mass (kg)", "Mass source", "Rigid to base"],
                        [[r.occurrence.name_path, r.link, _f(r.mass_kg, 4), r.mass_source, "yes" if ex.model.is_rigid(r.occurrence.path) else "no"]
                         for r in sorted(ex.components, key=lambda r: r.occurrence.name_path)]), ""]
    lines += ["## Discovered mate connectors", "",
              _md_table(["Connector", "Class", "ROS frame", "Owner", "Owner rigid"],
                        [[r.connector.name, r.classification, r.ros_frame or "", r.connector.owner_label, "yes" if r.owner_rigid else "no"]
                         for r in ex.inventory]), ""]
    return "\n".join(lines) + "\n"


def change_report(ex: Extraction, diffs: list[DiffRow], candidate_sha: str, plan_summary: list[str], apply_notes: list[str],
                  ready: bool, blocking: list[str], meta: dict[str, Any], decisions: list[tuple[str, str, str]]) -> str:
    o = meta["onshape"]
    major = [d for d in diffs if d.severity in ("major", "blocking")]
    lines = [
        "# BillieBot CAD Geometry Change Report",
        "",
        "> Generated by `billiebot-onshape compare` / `generate` - do not edit by hand.",
        "",
        f"**Onshape baseline:** {o['assembly_name']} - *{o['version_name']}* (`{o['version_id']}`)  ",
        f"**Candidate:** `hardware/geometry/candidate/geometry.yaml`  ",
        f"**Candidate SHA-256:** `{candidate_sha}`  ",
        f"**Integration ready:** {'yes' if ready else 'NO'}",
        "",
        "Nothing in the active robot configuration has been changed. The candidate is applied only by",
        "",
        "```bash",
        f"billiebot-onshape apply --approve-sha256 {candidate_sha}" + ("" if ready else " --allow-not-ready"),
        "```",
        "",
        "after review (run without `--approve-sha256` for a dry-run diff).",
        "",
    ]
    if blocking:
        lines += ["## Blocking issues", ""] + [f"- {b}" for b in blocking] + [""]
    lines += ["## Most significant differences (major / blocking)", "",
              _md_table(["Component", "Parameter", "Unit", "Existing", "CAD", "Abs. Δ", "Action", "Source"],
                        [[d.component, d.parameter, d.unit, d.existing_value, d.cad_value, d.absolute_difference, d.proposed_action, d.source_file]
                         for d in major]), "",
              "## Full comparison", "",
              _md_table(["Component", "Parameter", "Unit", "Existing", "CAD", "Abs. Δ", "Rel.", "Severity", "Action", "Review", "Notes"],
                        [[d.component, d.parameter, d.unit, d.existing_value, d.cad_value, d.absolute_difference,
                          _f(d.relative_difference, 4) if d.relative_difference is not None else "", d.severity, d.proposed_action,
                          "yes" if d.review_required else "no", d.notes] for d in diffs]), "",
              "## Files the candidate would change (apply dry-run)", ""]
    lines += [f"- {s}" for s in plan_summary] + [""]
    if apply_notes:
        lines += ["Calibration precedence notes:", ""] + [f"- {n}" for n in apply_notes] + [""]
    lines += ["## Decisions requiring approval", "", _md_table(["ID", "Decision", "Recommendation"], [list(d) for d in decisions]), ""]
    return "\n".join(lines) + "\n"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_catalogs(ex: Extraction, out_dir: Path) -> dict[str, str]:
    """Write the extraction catalogs; returns {artifact: relative path}."""
    files = {
        "connector_inventory": out_dir / "connector_inventory.csv",
        "extrinsics": out_dir / "extrinsics.csv",
        "component_geometry": out_dir / "component_geometry.csv",
        "mass_properties": out_dir / "mass_properties.yaml",
        "sensor_parameters": out_dir / "sensor_parameters.csv",
    }
    _csv(files["connector_inventory"], INVENTORY_COLUMNS, inventory_rows(ex))
    _csv(files["extrinsics"], EXTRINSICS_COLUMNS, extrinsics_rows(ex))
    _csv(files["component_geometry"], COMPONENT_COLUMNS, component_rows(ex))
    _yaml(files["mass_properties"], mass_document(ex), "# GENERATED by tools/onshape (billiebot-onshape extract). Do not edit.\n")
    _csv(files["sensor_parameters"], SENSOR_COLUMNS, sensor_rows(ex))
    return {k: rel_path(v, ex.config.repo_root) for k, v in files.items()}


def write_metadata(ex: Extraction, out_dir: Path, outputs: dict[str, str]) -> dict[str, Any]:
    meta = metadata_document(ex, outputs)
    _yaml(out_dir / "cad_metadata.yaml", meta, "# GENERATED by tools/onshape. Provenance of the CAD extraction (not deterministic: timestamp, commit).\n")
    return meta


def write_diff(rows: list[DiffRow], path: Path) -> None:
    _csv(path, DIFF_COLUMNS, diff_rows(rows))
