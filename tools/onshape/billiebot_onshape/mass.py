"""Mass properties: provenance per part, rigid-body aggregation per URDF link, completeness.

Verified API behaviour (BillieBot_CAD_ROS, v17):

* Part Studio mass properties (``massAsGroup=false``) return, per body, ``mass`` / ``volume`` as
  [nominal, min, max], ``centroid`` as 3 x [x, y, z] and ``inertia`` as 3 x 9 (row-major 3x3).
  Only the first (nominal) entry is used. Units: kg, m^3, m, kg m^2.
* ``inertia`` is about the body's own centroid, expressed along the Part Studio axes. This was
  verified by aggregating every part with the occurrence transforms and the parallel-axis theorem
  and reproducing Onshape's assembly mass properties to numerical precision (check MASS-AGG-*).
* With ``useMassPropertyOverrides=false`` parts that have no material report mass 0; with
  ``true`` the user's mass override is used. The COM / inertia of an overridden part are the
  uniform-density geometric values scaled to the override mass unless the COM / inertia overrides
  are themselves enabled (metadata ``Center of mass`` / ``Inertia`` ``useOverride``).
* The metadata endpoint states the provenance directly: ``Mass.value.useOverride``,
  ``Mass.value.override``, ``Mass.value.computed`` and ``computedPropertyError`` ("No material
  assigned."), plus the material and its density (property ``DENS``, kg/m^3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .config import Config, glob_match
from .fetch import RawData
from .geometry import ComponentRecord

MASS_SOURCES = ("explicit_override", "cad_material", "measured", "manufacturer", "estimated", "missing")


@dataclass
class PartMetadata:
    name: str | None = None
    use_override: bool | None = None
    override_kg: float | None = None
    computed_kg: float | None = None
    mass_error: str | None = None
    material: str | None = None
    density_kg_m3: float | None = None
    com_override: bool = False
    inertia_override: bool = False


def _metadata_for(raw: RawData, rec: ComponentRecord) -> PartMetadata | None:
    part = {"documentId": rec.occurrence.instance.document_id, "elementId": rec.occurrence.instance.element_id,
            "configuration": rec.occurrence.instance.configuration}
    el = raw.element_for_part(part)
    meta = raw.metadata.get(el)
    if not isinstance(meta, dict):
        return None
    item = next((it for it in meta.get("items") or [] if it.get("partId") == rec.occurrence.instance.part_id), None)
    if item is None:
        return None
    props = {p.get("name"): p for p in item.get("properties") or [] if isinstance(p, dict)}
    out = PartMetadata()
    name = (props.get("Name") or {}).get("value")
    out.name = str(name) if name else None
    mass = props.get("Mass") or {}
    value = mass.get("value")
    if isinstance(value, dict):
        out.use_override = bool(value.get("useOverride", False))
        out.override_kg = _float(value.get("override"))
        out.computed_kg = _float(value.get("computed"))
    out.mass_error = mass.get("computedPropertyError")
    material = (props.get("Material") or {}).get("value")
    if isinstance(material, dict):
        out.material = material.get("displayName") or material.get("id")
        for prop in material.get("properties") or []:
            if prop.get("name") == "DENS" and str(prop.get("units", "")).replace(" ", "") in ("kg/m^3", "kg/m3"):
                out.density_kg_m3 = _float(prop.get("value"))
    for key, attr in (("Center of mass", "com_override"), ("Inertia", "inertia_override")):
        val = (props.get(key) or {}).get("value")
        if isinstance(val, dict) and val.get("useOverride"):
            setattr(out, attr, True)
    return out


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _body(raw_bulk: Any, part_id: str | None) -> dict[str, Any] | None:
    if not isinstance(raw_bulk, dict) or not part_id:
        return None
    body = (raw_bulk.get("bodies") or {}).get(part_id)
    return body if isinstance(body, dict) else None


def _first(seq: Any, n: int) -> np.ndarray | None:
    if not isinstance(seq, list) or len(seq) < n:
        return None
    arr = np.asarray(seq[:n], dtype=float)
    return arr if np.all(np.isfinite(arr)) else None


def annotate_mass(components: list[ComponentRecord], raw: RawData, config: Config) -> None:
    """Fill mass, volume, COM, inertia and evidence-based provenance on every component."""
    rules = config.components.get("confidence_rules") or []
    density_limit = config.tol("mass", "implausible_density_kg_m3")
    for rec in components:
        inst = rec.occurrence.instance
        part = {"documentId": inst.document_id, "elementId": inst.element_id, "configuration": inst.configuration}
        el = raw.element_for_part(part)
        body = _body(raw.mass_override.get(el), inst.part_id)
        plain = _body(raw.mass_plain.get(el), inst.part_id)
        meta = _metadata_for(raw, rec)
        if body is None:
            rec.mass_source = "missing"
            rec.notes.append("mass properties unavailable for this part")
            continue
        mass = _first(body.get("mass"), 1)
        vol = _first(body.get("volume"), 1)
        rec.volume_m3 = float(vol[0]) if vol is not None else None
        rec.has_mass = bool(body.get("hasMass", False))
        rec.mass_kg = float(mass[0]) if (mass is not None and rec.has_mass) else None
        plain_mass = _first((plain or {}).get("mass"), 1)
        rec.mass_plain_kg = float(plain_mass[0]) if plain_mass is not None else None
        if rec.has_mass:
            rec.centroid_local = _first(body.get("centroid"), 3)
            inertia = _first(body.get("inertia"), 9)
            rec.inertia_local = inertia.reshape(3, 3) if inertia is not None else None

        # ---- provenance (evidence only) --------------------------------------------------------
        if meta is not None:
            rec.material = meta.material
            rec.part_name = meta.name
            if not rec.has_mass or rec.mass_kg in (None, 0.0):
                rec.mass_source = "missing"
                if meta.mass_error:
                    rec.notes.append(f"Onshape: {meta.mass_error}")
            elif meta.use_override:
                rec.mass_source = "explicit_override"
            elif meta.material and (meta.computed_kg or 0) > 0:
                rec.mass_source = "cad_material"
            else:
                rec.mass_source = "missing"
                rec.notes.append("mass present but provenance could not be established from metadata")
            if meta.density_kg_m3 is not None:
                rec.density_kg_m3, rec.density_source = meta.density_kg_m3, "material"
            if rec.mass_source == "explicit_override":
                rec.com_inertia_basis = (
                    "explicit COM/inertia override" if (meta.com_override and meta.inertia_override) else
                    "CAD geometry, uniform density scaled to override mass" + (" (COM overridden)" if meta.com_override else "")
                )
            elif rec.mass_source == "cad_material":
                rec.com_inertia_basis = "CAD geometry with assigned material density"
        else:
            # Fallback: compare override vs no-override responses.
            if not rec.has_mass or rec.mass_kg in (None, 0.0):
                rec.mass_source = "missing"
            elif rec.mass_plain_kg is not None and abs(rec.mass_plain_kg - rec.mass_kg) > 1e-12:
                rec.mass_source = "explicit_override"
                rec.notes.append("override inferred from API comparison (metadata unavailable)")
                rec.com_inertia_basis = "CAD geometry, uniform density scaled to override mass (inferred)"
            else:
                rec.mass_source = "cad_material"
                rec.notes.append("material-based mass inferred from API comparison (metadata unavailable)")
                rec.com_inertia_basis = "CAD geometry with assigned material density (inferred)"
        if rec.density_kg_m3 is None and rec.mass_kg and rec.volume_m3:
            rec.density_kg_m3 = rec.mass_kg / rec.volume_m3
            rec.density_source = "implied (mass / CAD volume)"
            if rec.density_kg_m3 > density_limit:
                rec.notes.append(
                    f"implied density {rec.density_kg_m3:,.0f} kg/m^3 exceeds {density_limit:,.0f}: the override mass "
                    "cannot be distributed over this CAD volume; the mass value or the simplified geometry needs review"
                )
        if rec.mass_source == "missing":
            rec.com_inertia_basis = ""
        for rule in rules:
            if glob_match(rec.mass_source, str(rule.get("mass_source", "*"))) and glob_match(rec.category, str(rule.get("category", "*"))):
                rec.confidence = str(rule.get("confidence", "none"))
                break


# --------------------------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------------------------


@dataclass
class RigidBody:
    mass: float
    com: np.ndarray          # in the reference frame
    inertia: np.ndarray      # about the COM, along the reference frame axes

    @staticmethod
    def empty() -> "RigidBody":
        return RigidBody(0.0, np.zeros(3), np.zeros((3, 3)))


def transform_body(mass: float, com_local: np.ndarray, inertia_local: np.ndarray, T_ref_local: np.ndarray) -> RigidBody:
    R, t = T_ref_local[:3, :3], T_ref_local[:3, 3]
    return RigidBody(mass, R @ com_local + t, R @ inertia_local @ R.T)


def combine(bodies: list[RigidBody]) -> RigidBody:
    """Sum masses; parallel-axis theorem to the combined COM."""
    total = sum(b.mass for b in bodies)
    if total <= 0.0:
        return RigidBody.empty()
    com = sum(b.mass * b.com for b in bodies) / total
    inertia = np.zeros((3, 3))
    for b in bodies:
        d = b.com - com
        inertia += b.inertia + b.mass * (float(d @ d) * np.eye(3) - np.outer(d, d))
    return RigidBody(total, com, inertia)


@dataclass
class LinkMass:
    link: str
    body: RigidBody                       # expressed in the link frame
    parts: list[str]
    missing_parts: list[str]
    supplemental: list[str]
    complete: bool


@dataclass
class MassSummary:
    total_cad: RigidBody                  # all parts with mass, in base_link
    links: dict[str, LinkMass]
    missing_parts: list[str]
    supplemental_defined: list[dict[str, Any]]
    supplemental_undefined: list[dict[str, Any]]
    onshape_assembly: RigidBody | None
    onshape_assembly_missing_count: int | None
    complete: bool
    notes: list[str] = field(default_factory=list)
    supplemental_accepted: list[dict[str, Any]] = field(default_factory=list)   # accepted omissions (D-5)
    supplemental_excluded: list[dict[str, Any]] = field(default_factory=list)   # include: false


def _onshape_assembly_body(raw: RawData, T_B_G: np.ndarray) -> tuple[RigidBody | None, int | None]:
    data = raw.assembly_mass
    if not isinstance(data, dict):
        return None, None
    if "bodies" in data:  # some variants wrap the result
        data = next(iter((data.get("bodies") or {}).values()), {})
    mass, com, inertia = _first(data.get("mass"), 1), _first(data.get("centroid"), 3), _first(data.get("inertia"), 9)
    if mass is None or com is None or inertia is None:
        return None, None
    body = transform_body(float(mass[0]), com, inertia.reshape(3, 3), T_B_G)
    return body, data.get("massMissingCount")


def aggregate(components: list[ComponentRecord], frames: dict, raw: RawData, config: Config, T_B_G: np.ndarray) -> MassSummary:
    in_base: dict[str, list[RigidBody]] = {}
    names: dict[str, list[str]] = {}
    missing: dict[str, list[str]] = {}
    cad_bodies: list[RigidBody] = []
    for rec in components:
        if rec.T_base is None:
            continue
        if rec.mass_kg is None or rec.mass_kg <= 0 or rec.centroid_local is None or rec.inertia_local is None:
            missing.setdefault(rec.link, []).append(rec.occurrence.name_path)
            continue
        body = transform_body(rec.mass_kg, rec.centroid_local, rec.inertia_local, rec.T_base)
        in_base.setdefault(rec.link, []).append(body)
        names.setdefault(rec.link, []).append(rec.occurrence.name_path)
        cad_bodies.append(body)

    supplemental_defined, supplemental_undefined, supp_by_link = [], [], {}
    supplemental_accepted, supplemental_excluded = [], []
    for item in config.supplemental.get("items") or []:
        if not item.get("include", True):
            supplemental_excluded.append(item)
            continue
        mass, pos = item.get("mass_kg"), item.get("position_m")
        if mass is None or pos is None or item.get("source") not in ("measured", "manufacturer", "estimated"):
            if item.get("disposition") == "accepted_omission":
                supplemental_accepted.append(item)   # owner-accepted approximation (D-5): no invented mass
            else:
                supplemental_undefined.append(item)
            continue
        supplemental_defined.append(item)
        point = RigidBody(float(mass), np.asarray(pos, float), np.zeros((3, 3)))
        in_base.setdefault(item.get("link", "chassis"), []).append(point)
        supp_by_link.setdefault(item.get("link", "chassis"), []).append(str(item.get("name")))

    links: dict[str, LinkMass] = {}
    for link in sorted(set(in_base) | set(missing)):
        frame = frames.get(link)
        T_B_L = None if frame is None or frame.pose_base is None else frame.pose_base.T
        combined_base = combine(in_base.get(link, []))
        if T_B_L is not None:
            R, t = T_B_L[:3, :3], T_B_L[:3, 3]
            body = RigidBody(combined_base.mass, R.T @ (combined_base.com - t), R.T @ combined_base.inertia @ R)
        else:
            body = combined_base
        links[link] = LinkMass(
            link=link, body=body, parts=sorted(names.get(link, [])), missing_parts=sorted(missing.get(link, [])),
            supplemental=supp_by_link.get(link, []),
            complete=not missing.get(link) and not any(i.get("link", "chassis") == link for i in supplemental_undefined),
        )
        if T_B_L is None:
            links[link].missing_parts.append(f"(link frame {link!r} unresolved; values expressed in base_link)")

    total = combine(cad_bodies)  # CAD parts only (supplemental point masses excluded)
    asm_body, asm_missing = _onshape_assembly_body(raw, T_B_G)
    all_missing = sorted(p for parts in missing.values() for p in parts)
    return MassSummary(
        total_cad=total, links=links, missing_parts=all_missing, supplemental_defined=supplemental_defined,
        supplemental_undefined=supplemental_undefined, onshape_assembly=asm_body, onshape_assembly_missing_count=asm_missing,
        complete=not all_missing and not supplemental_undefined,
        supplemental_accepted=supplemental_accepted, supplemental_excluded=supplemental_excluded,
    )
