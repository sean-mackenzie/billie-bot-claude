"""Nominal CAD-based URDF inertial model (decision D-5): validity checks, URDF reconstruction and
empirical identification of the Onshape inertia conventions.

Conventions (verified, see `identify_conventions`)
-------------------------------------------------
* Onshape part inertia is the inertia TENSOR (products of inertia stored as -integral(x y dm)),
  about the part's own centre of mass, along the Part Studio axes, in kg m^2.
* URDF ``<inertia ixx ixy ixz iyy iyz izz>`` are the same tensor entries, about the
  ``<inertial><origin>`` point (the link COM here), along the inertial-origin axes (rpy = 0 here,
  i.e. the link axes).
* A part tensor is rotated with I_L = R I R^T (R = rotation part -> link) and moved to the link
  COM with the parallel-axis theorem I_O = I_C + m (|d|^2 E - d d^T).
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .geometry import ComponentRecord
from .mass import RigidBody, combine, transform_body
from .transforms import make_transform, rpy_to_matrix

INERTIA_KEYS = {"ixx": (0, 0), "ixy": (0, 1), "ixz": (0, 2), "iyy": (1, 1), "iyz": (1, 2), "izz": (2, 2)}


def sig(value: float, digits: int = 12) -> float:
    """Round to significant digits (inertia values span many decades; fixed decimals would lose them)."""
    v = float(value)
    if v == 0.0 or not math.isfinite(v):
        return 0.0 if v == 0.0 else v
    out = float(f"{v:.{digits}g}")
    return 0.0 if out == 0 else out


def tensor_from_dict(d: dict[str, float]) -> np.ndarray:
    I = np.zeros((3, 3))
    for k, (i, j) in INERTIA_KEYS.items():
        I[i, j] = I[j, i] = float(d[k])
    return I


def tensor_to_dict(I: np.ndarray, digits: int = 12) -> dict[str, float]:
    return {k: sig(I[i, j], digits) for k, (i, j) in INERTIA_KEYS.items()}


def principal_moments(I: np.ndarray) -> np.ndarray:
    return np.sort(np.linalg.eigvalsh(0.5 * (I + I.T)))


def inertia_problems(mass: float, com: np.ndarray, I: np.ndarray, tol: dict[str, float]) -> list[str]:
    """Physical validity of one rigid body's inertial parameters."""
    problems = []
    if not (math.isfinite(mass) and mass > tol.get("min_mass_kg", 0.0)):
        problems.append(f"mass {mass!r} is not positive and finite")
    if not np.all(np.isfinite(com)):
        problems.append("centre of mass is not finite")
    if not np.all(np.isfinite(I)):
        return problems + ["inertia tensor is not finite"]
    if float(np.max(np.abs(I - I.T))) > tol.get("symmetry_abs", 1e-12):
        problems.append("inertia tensor is not symmetric")
    p = principal_moments(I)
    if p[0] <= tol.get("min_principal_moment", 0.0):
        problems.append(f"principal moment {p[0]:.3e} is not strictly positive")
    rel = tol.get("triangle_rel", 1e-9)
    if p[0] + p[1] < p[2] * (1.0 - rel):
        problems.append(f"triangle inequality violated: {p[0]:.3e} + {p[1]:.3e} < {p[2]:.3e}")
    return problems


# --------------------------------------------------------------------------------------------
# URDF reconstruction
# --------------------------------------------------------------------------------------------


@dataclass
class UrdfInertial:
    link: str
    mass: float
    com: np.ndarray            # in the link frame
    rpy: np.ndarray            # inertial-origin rotation
    inertia: np.ndarray        # about the COM along the inertial-origin axes
    T_root_link: np.ndarray | None = None

    def in_root(self) -> RigidBody:
        assert self.T_root_link is not None
        T_inertial = self.T_root_link @ make_transform(rpy_to_matrix(*self.rpy), self.com)
        return RigidBody(self.mass, T_inertial[:3, 3], T_inertial[:3, :3] @ self.inertia @ T_inertial[:3, :3].T)


@dataclass
class UrdfMassModel:
    root: str
    inertials: dict[str, UrdfInertial]
    massless_links: list[str]
    total: RigidBody
    problems: list[str] = field(default_factory=list)


def _floats(text: str | None, n: int, default: str) -> np.ndarray:
    vals = [float(v) for v in (text or default).split()]
    if len(vals) != n:
        raise ValueError(f"expected {n} numbers, got {text!r}")
    return np.asarray(vals, float)


def urdf_mass_model(xml_text: str, root_name: str = "base_link") -> UrdfMassModel:
    """Every <inertial> of an expanded URDF, placed at zero joint angles and summed in the root frame."""
    root = ET.fromstring(xml_text)
    inertials: dict[str, UrdfInertial] = {}
    massless = []
    for link in root.findall("link"):
        name = link.get("name")
        el = link.find("inertial")
        if el is None:
            massless.append(name)
            continue
        origin = el.find("origin")
        inert = el.find("inertia")
        I = np.zeros((3, 3))
        for k, (i, j) in INERTIA_KEYS.items():
            I[i, j] = I[j, i] = float(inert.get(k, "0"))
        inertials[name] = UrdfInertial(
            link=name, mass=float(el.find("mass").get("value")),
            com=_floats(origin.get("xyz") if origin is not None else None, 3, "0 0 0"),
            rpy=_floats(origin.get("rpy") if origin is not None else None, 3, "0 0 0"), inertia=I)
    parent_of: dict[str, tuple[str, np.ndarray]] = {}
    for j in root.findall("joint"):
        o = j.find("origin")
        T = make_transform(rpy_to_matrix(*_floats(o.get("rpy") if o is not None else None, 3, "0 0 0")),
                           _floats(o.get("xyz") if o is not None else None, 3, "0 0 0"))
        parent_of[j.find("child").get("link")] = (j.find("parent").get("link"), T)
    problems = []

    def pose(link: str) -> np.ndarray:
        T, cur, guard = np.eye(4), link, 0
        while cur != root_name:
            if cur not in parent_of or guard > 100:
                raise ValueError(f"link {link!r} is not connected to {root_name!r}")
            parent, Tj = parent_of[cur]
            T = Tj @ T
            cur, guard = parent, guard + 1
        return T

    for name, ui in inertials.items():
        try:
            ui.T_root_link = pose(name)
        except ValueError as exc:
            problems.append(str(exc))
    total = combine([ui.in_root() for ui in inertials.values() if ui.T_root_link is not None])
    return UrdfMassModel(root=root_name, inertials=inertials, massless_links=massless, total=total, problems=problems)


def compare_bodies(a: RigidBody, b: RigidBody) -> dict[str, float]:
    return {
        "mass_rel": abs(a.mass - b.mass) / max(abs(b.mass), 1e-12),
        "com_mm": float(np.linalg.norm(a.com - b.com)) * 1000.0,
        "inertia_rel": float(np.linalg.norm(a.inertia - b.inertia)) / max(float(np.linalg.norm(b.inertia)), 1e-12),
    }


# --------------------------------------------------------------------------------------------
# Convention identification (data-driven, not assumed)
# --------------------------------------------------------------------------------------------


def _flip_products(I: np.ndarray) -> np.ndarray:
    return 2.0 * np.diag(np.diag(I)) - I


def identify_conventions(components: list[ComponentRecord], onshape_assembly: RigidBody | None) -> dict[str, Any] | None:
    """Aggregate every part under competing hypotheses and compare with Onshape's own assembly result.

    H_tensor_centroid (adopted)  stored = tensor, about the part COM
    H_product_sign               stored products of inertia = +integral(x y dm)
    H_origin_reference           stored tensor is about the Part Studio origin, not the COM
    The adopted hypothesis is confirmed only if it reproduces the assembly result and the
    alternatives do not (otherwise the data cannot discriminate and the result says so).
    """
    if onshape_assembly is None:
        return None
    parts = [c for c in components if c.T_base is not None and c.mass_kg and c.centroid_local is not None and c.inertia_local is not None]
    if not parts:
        return None

    def aggregate(convert) -> RigidBody:
        return combine([transform_body(c.mass_kg, c.centroid_local, convert(c), c.T_base) for c in parts])

    def err(body: RigidBody, ref: RigidBody) -> float:
        return float(np.linalg.norm(body.inertia - ref.inertia)) / max(float(np.linalg.norm(ref.inertia)), 1e-12)

    adopted = err(aggregate(lambda c: c.inertia_local), onshape_assembly)
    # Under H_product_sign the stored values (parts AND assembly) have flipped products: convert
    # parts to tensors, aggregate, convert back, compare with the stored assembly.
    sign_agg = aggregate(lambda c: _flip_products(c.inertia_local))
    sign = err(RigidBody(sign_agg.mass, sign_agg.com, _flip_products(sign_agg.inertia)), onshape_assembly)

    def about_origin(c: ComponentRecord) -> np.ndarray:
        d = c.centroid_local
        return c.inertia_local - c.mass_kg * (float(d @ d) * np.eye(3) - np.outer(d, d))

    origin = err(aggregate(about_origin), onshape_assembly)
    return {"parts": len(parts), "adopted_error": adopted, "product_sign_error": sign, "origin_reference_error": origin}
