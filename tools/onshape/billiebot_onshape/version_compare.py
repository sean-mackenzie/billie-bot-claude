"""Compare two extractions of the same assembly at different immutable versions.

Used to confirm that a new CAD version changes only what it is meant to change (e.g. mass
corrections) and to expose any unexpected change of occurrence placement, orientation, part
dimensions or mate-connector definitions. The previous version is read ONLY from its own cached
responses (cache keys contain the version id); it never contributes to the candidate.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from .extraction import Extraction
from .transforms import rotation_angle_between

POS_TOL_MM = 1e-6
ROT_TOL_DEG = 1e-6
DIM_TOL_MM = 1e-6
MASS_TOL_KG = 1e-9


@dataclass
class VersionDiffRow:
    category: str        # occurrence | part_geometry | mass | connector | frame | mate | total
    item: str
    quantity: str
    previous: Any
    current: Any
    difference: Any
    classification: str  # unchanged | intended_mass_correction | unexpected_geometry_change | joint_dof | added | removed
    notes: str = ""


def _fmt(v: Any, nd: int = 6) -> Any:
    if v is None:
        return None
    if isinstance(v, (float, np.floating)):
        return round(float(v), nd)
    if isinstance(v, (list, tuple, np.ndarray)):
        return [round(float(x), nd) for x in v]
    return v


def compare_extractions(prev: Extraction, cur: Extraction) -> list[VersionDiffRow]:
    rows: list[VersionDiffRow] = []
    p_comp = {c.occurrence.name_path: c for c in prev.components}
    c_comp = {c.occurrence.name_path: c for c in cur.components}
    for name in sorted(set(p_comp) | set(c_comp)):
        a, b = p_comp.get(name), c_comp.get(name)
        if a is None or b is None:
            rows.append(VersionDiffRow("occurrence", name, "presence", a is not None, b is not None, None,
                                       "added" if a is None else "removed", "occurrence added/removed: unexpected for a mass-only revision"))
            continue
        dofs = cur.model.dof_mates_by_occurrence.get(b.occurrence.path, [])
        if not dofs and not cur.model.is_rigid(b.occurrence.path):
            dofs = ["not rigidly fixed to base_link (moves with a revolute part)"]
        if a.T_base is not None and b.T_base is not None:
            dt = float(np.linalg.norm(a.T_base[:3, 3] - b.T_base[:3, 3])) * 1000
            dr = math.degrees(rotation_angle_between(a.T_base[:3, :3], b.T_base[:3, :3]))
            moved = dt > POS_TOL_MM or dr > ROT_TOL_DEG
            cls = "unchanged" if not moved else ("joint_dof" if dofs else "unexpected_geometry_change")
            rows.append(VersionDiffRow("occurrence", name, "placement (translation mm / rotation deg)", None, None,
                                       [round(dt, 6), round(dr, 6)], cls,
                                       f"owner has degrees of freedom ({', '.join(dofs)}); CAD pose of a moving part" if moved and dofs else ""))
        if a.bbox_low is not None and b.bbox_low is not None:
            dd = float(np.max(np.abs((a.bbox_high - a.bbox_low) - (b.bbox_high - b.bbox_low)))) * 1000
            rows.append(VersionDiffRow("part_geometry", name, "part bounding box (mm)", _fmt((a.bbox_high - a.bbox_low) * 1000, 4),
                                       _fmt((b.bbox_high - b.bbox_low) * 1000, 4), round(dd, 6),
                                       "unchanged" if dd <= DIM_TOL_MM else "unexpected_geometry_change"))
        if a.volume_m3 is not None and b.volume_m3 is not None:
            dv = abs(a.volume_m3 - b.volume_m3) * 1e9
            rows.append(VersionDiffRow("part_geometry", name, "volume (mm^3)", _fmt(a.volume_m3 * 1e9, 3), _fmt(b.volume_m3 * 1e9, 3), round(dv, 6),
                                       "unchanged" if dv <= 1e-3 else "unexpected_geometry_change"))
        ma, mb = a.mass_kg, b.mass_kg
        if ma != mb and not (ma is not None and mb is not None and abs(ma - mb) <= MASS_TOL_KG):
            rows.append(VersionDiffRow("mass", name, "mass (kg)", _fmt(ma), _fmt(mb), None if ma is None or mb is None else _fmt(mb - ma),
                                       "intended_mass_correction", f"source {a.mass_source} -> {b.mass_source}"))
        else:
            rows.append(VersionDiffRow("mass", name, "mass (kg)", _fmt(ma), _fmt(mb), 0.0 if ma is not None else None, "unchanged"))
    p_con = {(r.name, r.owner_label): r for r in prev.model.connectors}
    c_con = {(r.name, r.owner_label): r for r in cur.model.connectors}
    for key in sorted(set(p_con) | set(c_con)):
        a, b = p_con.get(key), c_con.get(key)
        label = f"{key[0]} @ {key[1]}"
        if a is None or b is None:
            rows.append(VersionDiffRow("connector", label, "presence", a is not None, b is not None, None, "added" if a is None else "removed"))
            continue
        if a.T_global is None or b.T_global is None:
            continue
        dt = float(np.linalg.norm(a.T_global[:3, 3] - b.T_global[:3, 3])) * 1000
        dr = math.degrees(rotation_angle_between(a.T_global[:3, :3], b.T_global[:3, :3]))
        owner_moves = not cur.model.is_rigid(b.owner_path) if b.owner_path else False
        moved = dt > POS_TOL_MM or dr > ROT_TOL_DEG
        rows.append(VersionDiffRow("connector", label, "global pose (translation mm / rotation deg)", None, None, [round(dt, 6), round(dr, 6)],
                                   "unchanged" if not moved else ("joint_dof" if owner_moves else "unexpected_geometry_change"),
                                   "owner occurrence can rotate (wheel hub); the frame is rebuilt from origin + axis" if moved and owner_moves else ""))
    for key in sorted(set(prev.frames) | set(cur.frames)):
        a, b = prev.frames.get(key), cur.frames.get(key)
        if a is None or b is None or a.pose_base is None or b.pose_base is None:
            if (a is None) != (b is None) or (a and b and (a.pose_base is None) != (b.pose_base is None)):
                rows.append(VersionDiffRow("frame", key, "resolution", a.status if a else None, b.status if b else None, None,
                                           "unexpected_geometry_change"))
            continue
        dt = float(np.linalg.norm(a.pose_base.xyz_m - b.pose_base.xyz_m)) * 1000
        dr = math.degrees(rotation_angle_between(a.pose_base.R, b.pose_base.R))
        rows.append(VersionDiffRow("frame", key, "pose in base_link (translation mm / rotation deg)", None, None, [round(dt, 6), round(dr, 6)],
                                   "unchanged" if dt <= POS_TOL_MM and dr <= ROT_TOL_DEG else "unexpected_geometry_change"))
    pm = sorted((m.name, m.mate_type) for m in prev.model.mates)
    cm = sorted((m.name, m.mate_type) for m in cur.model.mates)
    rows.append(VersionDiffRow("mate", "all mates", "(name, type) set", len(pm), len(cm), None, "unchanged" if pm == cm else "unexpected_geometry_change",
                               "" if pm == cm else f"added {sorted(set(cm) - set(pm))}, removed {sorted(set(pm) - set(cm))}"))
    if prev.mass and cur.mass:
        rows.append(VersionDiffRow("total", "assembly", "total CAD mass (kg)", _fmt(prev.mass.total_cad.mass), _fmt(cur.mass.total_cad.mass),
                                   _fmt(cur.mass.total_cad.mass - prev.mass.total_cad.mass), "intended_mass_correction"))
        rows.append(VersionDiffRow("total", "assembly", "COM in base_link (mm)", _fmt(prev.mass.total_cad.com * 1000, 3),
                                   _fmt(cur.mass.total_cad.com * 1000, 3), _fmt((cur.mass.total_cad.com - prev.mass.total_cad.com) * 1000, 3),
                                   "intended_mass_correction", "consequence of the mass corrections"))
        rows.append(VersionDiffRow("total", "assembly", "parts without mass", len(prev.mass.missing_parts), len(cur.mass.missing_parts), None,
                                   "intended_mass_correction", ", ".join(prev.mass.missing_parts)))
    return rows


def summarize_diff(rows: list[VersionDiffRow]) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        out[r.classification] = out.get(r.classification, 0) + 1
    return out
