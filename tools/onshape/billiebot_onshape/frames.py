"""Resolution of configured ROS frames from discovered Onshape mate connectors."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .assembly import AssemblyModel, ConnectorRecord
from .config import AXIS_INDEX, Config, FrameSpec, glob_match
from .transforms import (
    PoseReport,
    TransformError,
    angle_between_vectors,
    invert,
    make_transform,
    pose_report,
    relative,
    standard_optical_rotation,
)

# Frame status vocabulary (also used in the extrinsics catalog).
REQUIRED_PRESENT = "required_present"
REQUIRED_MISSING = "required_missing"
OPTIONAL_PRESENT = "optional_present"
OPTIONAL_MISSING = "optional_missing"
DERIVED = "derived_from_convention"
AMBIGUOUS = "ambiguous"
INVALID = "invalid"
UNRESOLVED_PARENT = "unresolved_parent"
EXCLUDED = "excluded_not_applicable"          # hardware component excluded from the current profile
EXCLUDED_PRESENT = "excluded_but_present_in_cad"  # excluded, yet the CAD still defines the connector


@dataclass
class FrameResult:
    spec: FrameSpec
    status: str
    connector: ConnectorRecord | None = None
    T_global: np.ndarray | None = None          # policy-applied pose in the Onshape global frame
    T_global_raw: np.ndarray | None = None      # pose exactly as extracted (before axis_only)
    T_parent: np.ndarray | None = None          # pose relative to the configured parent
    pose: PoseReport | None = None              # report of T_parent
    pose_base: PoseReport | None = None         # report relative to base_link
    owner_rigid: bool | None = None
    cad_spin_about_axis_deg: float | None = None
    axis_error_deg: float | None = None
    notes: list[str] = field(default_factory=list)
    source: str = "onshape"

    @property
    def resolved(self) -> bool:
        return self.T_parent is not None

    @property
    def present_in_cad(self) -> bool:
        return self.status in (REQUIRED_PRESENT, OPTIONAL_PRESENT)


@dataclass
class InventoryRow:
    connector: ConnectorRecord
    classification: str  # mapped | datum | mount | unmapped_frame | other
    ros_frame: str | None
    owner_rigid: bool | None


def _axis_only(T_raw: np.ndarray, spec: FrameSpec, T_global_parent: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Rebuild a stationary joint frame from origin + spin axis.

    z_nom = the connector's configured local axis (in global coordinates); x_nom = the parent's
    forward (+X) direction projected onto the plane normal to the axis; y_nom = z_nom x x_nom.
    Returns (T, cad_spin_deg, axis_error_deg): the CAD's arbitrary rotation about the axis is
    reported, never used.
    """
    assert spec.axis_local is not None and spec.axis_expected_in_parent is not None
    R_raw = T_raw[:3, :3]
    axis_g = R_raw[:, AXIS_INDEX[spec.axis_local]].copy()
    R_gp = T_global_parent[:3, :3]
    expected_g = R_gp @ np.asarray(spec.axis_expected_in_parent, float)
    axis_err = math.degrees(angle_between_vectors(axis_g, expected_g))
    forward_g = R_gp[:, 0]
    x_nom = forward_g - np.dot(forward_g, axis_g) * axis_g
    if np.linalg.norm(x_nom) < 1e-6:
        raise TransformError(f"{spec.connector}: spin axis is parallel to the parent's forward axis; cannot build a nominal frame")
    x_nom /= np.linalg.norm(x_nom)
    a = axis_g / np.linalg.norm(axis_g)
    # Place the spin axis on the configured local axis; keep the frame right-handed.
    if spec.axis_local == "z":      # x = forward, z = axis, y = z cross x
        R = np.column_stack([x_nom, np.cross(a, x_nom), a])
        ref_col = 0
    elif spec.axis_local == "y":    # x = forward, y = axis, z = x cross y
        R = np.column_stack([x_nom, a, np.cross(x_nom, a)])
        ref_col = 0
    else:                           # x = axis, z = parent up projected, y = z cross x
        up = R_gp[:, 2] - np.dot(R_gp[:, 2], a) * a
        if np.linalg.norm(up) < 1e-6:
            raise TransformError(f"{spec.connector}: spin axis is parallel to the parent's up axis")
        up /= np.linalg.norm(up)
        R = np.column_stack([a, np.cross(up, a), up])
        ref_col = 1
    # CAD spin: signed angle about the axis between the nominal and the extracted reference axis.
    nominal_ref, raw_ref = R[:, ref_col], R_raw[:, ref_col]
    spin = math.degrees(math.atan2(float(np.dot(np.cross(nominal_ref, raw_ref), a)), float(np.dot(nominal_ref, raw_ref))))
    return make_transform(R, T_raw[:3, 3]), spin, axis_err


def _select(model: AssemblyModel, spec: FrameSpec) -> tuple[ConnectorRecord | None, str | None]:
    candidates = [c for c in model.connectors_named(spec.connector) if not c.suppressed]
    if spec.occurrence:
        candidates = [c for c in candidates if glob_match(c.owner_label, spec.occurrence)]
    if not candidates:
        suppressed = [c for c in model.connectors_named(spec.connector) if c.suppressed]
        return None, ("connector exists but is suppressed" if suppressed else None)
    if len(candidates) > 1:
        owners = ", ".join(sorted(c.owner_label for c in candidates))
        return None, f"AMBIGUOUS: {len(candidates)} connectors named {spec.connector!r} (owners: {owners}); add an `occurrence` selector"
    return candidates[0], None


def resolve_frames(model: AssemblyModel, config: Config) -> dict[str, FrameResult]:
    """Resolve every configured frame. Keys are FrameSpec.key (ROS frame name or connector)."""
    results: dict[str, FrameResult] = {}
    base_name = config.raw["frames"].get("global", {}).get("base_frame", "base_link")

    # 1) Global (policy-applied) poses, base frame first, then parents before children.
    pending = list(config.frames)
    progress = True
    while pending and progress:
        progress = False
        for spec in list(pending):
            parent_res = results.get(spec.parent) if spec.parent else None
            if spec.parent and parent_res is None:
                continue  # parent not processed yet
            pending.remove(spec)
            progress = True
            results[spec.key] = _resolve_one(model, spec, parent_res)
    for spec in pending:  # pragma: no cover - config loader rejects cycles/unknown parents
        results[spec.key] = FrameResult(spec, UNRESOLVED_PARENT, notes=["parent never resolved"])

    # 2) Parent-relative and base-relative reports.
    base = results.get(base_name)
    T_G_B = base.T_global if base is not None else None
    for res in results.values():
        if res.T_global is None:
            continue
        parent_res = results.get(res.spec.parent) if res.spec.parent else None
        try:
            if res.spec.parent is None:
                res.T_parent = res.T_global.copy()
            elif parent_res is not None and parent_res.T_global is not None:
                res.T_parent = relative(parent_res.T_global, res.T_global)
            else:
                res.status = UNRESOLVED_PARENT if res.status not in (REQUIRED_MISSING, OPTIONAL_MISSING) else res.status
                res.notes.append(f"parent frame {res.spec.parent!r} is unresolved; relative pose unavailable")
            if res.T_parent is not None:
                res.pose = pose_report(res.T_parent)
            if T_G_B is not None:
                res.pose_base = pose_report(relative(T_G_B, res.T_global))
        except TransformError as exc:
            res.status = INVALID
            res.notes.append(f"invalid transform: {exc}")
            res.T_parent, res.pose = None, None
    return results


def _resolve_one(model: AssemblyModel, spec: FrameSpec, parent: FrameResult | None) -> FrameResult:
    if spec.excluded:
        rec, _ = _select(model, spec)
        if rec is None:
            return FrameResult(spec, EXCLUDED, notes=[
                f"hardware component {spec.hardware!r} is excluded from the current hardware profile; "
                "frame not applicable (not required, not derived, not written to the operational geometry)"])
        res = _resolve_present(model, spec, parent, rec, OPTIONAL_PRESENT)
        res.status = EXCLUDED_PRESENT
        res.notes.append(f"connector present in CAD although hardware component {spec.hardware!r} is excluded; "
                         "catalogued for review only")
        return res
    present_status = REQUIRED_PRESENT if spec.required else OPTIONAL_PRESENT
    missing_status = REQUIRED_MISSING if spec.required else OPTIONAL_MISSING
    rec, problem = _select(model, spec)
    if rec is None:
        if problem and problem.startswith("AMBIGUOUS"):
            return FrameResult(spec, AMBIGUOUS, notes=[problem])
        res = FrameResult(spec, missing_status, notes=[problem] if problem else [f"connector {spec.connector!r} not found in assembly"])
        if spec.derive_if_missing == "standard_optical" and parent is not None and parent.T_global is not None:
            res.T_global = parent.T_global @ make_transform(standard_optical_rotation())
            res.status = DERIVED
            res.source = "derived:standard_optical_convention"
            res.notes.append(f"derived from {spec.parent} with rpy(-pi/2, 0, -pi/2); not measured in CAD")
        return res
    return _resolve_present(model, spec, parent, rec, present_status)


def _resolve_present(model: AssemblyModel, spec: FrameSpec, parent: FrameResult | None, rec: ConnectorRecord,
                     present_status: str) -> FrameResult:
    res = FrameResult(spec, present_status, connector=rec)
    if rec.error or rec.T_global is None:
        res.status = INVALID
        res.notes.append(rec.error or "connector transform unresolved")
        return res
    res.T_global_raw = rec.T_global
    res.owner_rigid = model.is_rigid(rec.owner_path) if rec.owner_path else True
    if spec.orientation_policy == "axis_only":
        if parent is None or parent.T_global is None:
            res.status = INVALID
            res.notes.append("axis_only policy needs a resolved parent frame")
            return res
        try:
            res.T_global, res.cad_spin_about_axis_deg, res.axis_error_deg = _axis_only(rec.T_global, spec, parent.T_global)
        except TransformError as exc:
            res.status = INVALID
            res.notes.append(str(exc))
            return res
        if not res.owner_rigid:
            dofs = model.dof_mates_by_occurrence.get(rec.owner_path, [])
            res.notes.append(
                "owner occurrence can move relative to base_link (" + (", ".join(dofs) or "not fastened") +
                "); orientation rebuilt from spin axis + parent forward direction; CAD spin angle ignored"
            )
    else:
        res.T_global = rec.T_global
        if not res.owner_rigid:
            dofs = model.dof_mates_by_occurrence.get(rec.owner_path, [])
            res.notes.append("WARNING: owner occurrence is not rigidly fixed to base_link (" + (", ".join(dofs) or "not fastened") +
                             "); extracted orientation may reflect an arbitrary CAD pose")
    return res


def connector_inventory(model: AssemblyModel, config: Config) -> list[InventoryRow]:
    mapped = {spec.connector: spec for spec in config.frames}
    prefixes = config.raw["frames"].get("prefixes") or {}
    rows: list[InventoryRow] = []
    for rec in sorted(model.connectors, key=lambda c: (c.name, c.owner_label)):
        spec = mapped.get(rec.name)
        if spec is not None:
            cls = "mapped" if spec.ros_frame else "mapped_datum"
        else:
            kind = next((v for p, v in prefixes.items() if rec.name.startswith(p)), None)
            cls = {"ros_frame": "unmapped_frame", "datum": "datum", "mount": "mount"}.get(kind or "", "other")
        rigid = model.is_rigid(rec.owner_path) if rec.owner_path else True
        rows.append(InventoryRow(rec, cls, spec.ros_frame if spec else None, rigid))
    return rows


def transform_to_base(results: dict[str, FrameResult], base_frame: str = "base_link") -> np.ndarray:
    """T_B_G: maps Onshape global coordinates into base_link (requires a resolved base frame)."""
    base = results.get(base_frame)
    if base is None or base.T_global is None:
        raise TransformError(f"base frame {base_frame!r} is not resolved; cannot express geometry in base_link")
    return invert(base.T_global)
