"""Read-only extraction of the geometry currently defined in the BillieBot software.

Two repository architectures are supported:

* **Legacy (pre-application)** - no operational ``billiebot_description/config/geometry.yaml``.
  Xacro files are parsed as XML; ``${...}`` expressions are evaluated with a restricted arithmetic
  evaluator (numbers, ``pi``, + - * / **, parentheses and properties declared in the same file).
* **Integrated (post-application)** - the operational ``geometry.yaml`` written by `apply` is the
  authoritative current software geometry (the xacro reads it); frames, drive geometry, collision
  primitives, inertials and the hardware profile are read from it, ROS parameter files (base
  driver, Nav2) from their YAML. The stored *candidate* is never used as a substitute.

A value that cannot be resolved is returned as an ``ExistingValue`` with ``value=None`` and an
``unresolved`` diagnostic (never zero, never an exception, never a stale legacy value). No
unrestricted ``eval``/``exec`` is used anywhere. Nothing here writes to the repository.
"""

from __future__ import annotations

import ast
import math
import operator
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

XACRO_NS = "http://www.ros.org/wiki/xacro"
_X = f"{{{XACRO_NS}}}"
_EXPR = re.compile(r"\$\{([^}]*)\}")

_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
_UNOPS = {ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr: str, names: dict[str, float]) -> float:
    def ev(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id == "pi":
                return math.pi
            if node.id in names:
                return float(names[node.id])
            raise ValueError(f"unknown name {node.id!r}")
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNOPS:
            return _UNOPS[type(node.op)](ev(node.operand))
        raise ValueError(f"unsupported expression element {type(node).__name__}")

    return ev(ast.parse(expr.strip(), mode="eval"))


def substitute(text: str, names: dict[str, float]) -> str:
    return _EXPR.sub(lambda m: repr(safe_eval(m.group(1), names)), text)


def numbers(text: str | None, names: dict[str, float]) -> list[float] | None:
    if text is None:
        return None
    return [float(v) for v in substitute(text, names).split()]


@dataclass
class ExistingValue:
    value: Any
    file: str
    line: int | None
    locator: str
    role: str = "operational"
    unresolved: str | None = None       # diagnostic when the value exists but could not be resolved

    @property
    def source(self) -> str:
        return f"{self.file}:{self.line}" if self.line else self.file


class XacroFile:
    def __init__(self, repo_root: Path, rel: str):
        self.rel = rel
        self.path = repo_root / rel
        self.text = self.path.read_text(encoding="utf-8")
        self.root = ET.fromstring(self.text)
        self.props: dict[str, float] = {}
        for el in self.root.iter(f"{_X}property"):
            try:
                self.props[el.get("name", "")] = safe_eval(el.get("value", "").strip("${} "), self.props) \
                    if "${" in el.get("value", "") else float(el.get("value", ""))
            except (ValueError, SyntaxError):
                continue

    def line_of(self, pattern: str) -> int | None:
        match = re.search(pattern, self.text)
        return self.text.count("\n", 0, match.start()) + 1 if match else None

    def joint(self, name: str) -> ET.Element | None:
        return next((j for j in self.root.iter("joint") if j.get("name") == name), None)

    def link(self, name: str) -> ET.Element | None:
        return next((lk for lk in self.root.iter("link") if lk.get("name") == name), None)

    def macro_call(self, macro: str) -> ET.Element | None:
        return next(iter(self.root.iter(f"{_X}{macro}")), None)


def _origin(el: ET.Element | None, props: dict[str, float]) -> dict[str, Any] | None:
    if el is None:
        return None
    origin = el.find("origin")
    xyz = numbers(origin.get("xyz", "0 0 0") if origin is not None else "0 0 0", props)
    rpy = numbers(origin.get("rpy", "0 0 0") if origin is not None else "0 0 0", props)
    return {"xyz": xyz, "rpy": rpy}


OPERATIONAL_GEOMETRY = "billiebot_ws/src/billiebot_description/config/geometry.yaml"


def load_operational_geometry(repo_root: Path) -> tuple[dict[str, Any] | None, str | None]:
    """(operational geometry, problem). (None, None) for a legacy repository (file absent)."""
    path = repo_root / OPERATIONAL_GEOMETRY
    if not path.is_file():
        return None, None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return None, f"{OPERATIONAL_GEOMETRY}: invalid YAML ({exc})"
    if not isinstance(data, dict):
        return None, f"{OPERATIONAL_GEOMETRY}: top level is not a mapping"
    from .generate import validate_geometry_schema   # local import: generate imports extraction

    problems = validate_geometry_schema(data)
    return data, ("; ".join(problems) if problems else None)


def _yaml_text_line(repo_root: Path, rel: str, dotted: str) -> int | None:
    try:
        return _yaml_key_line((repo_root / rel).read_text(encoding="utf-8"), dotted)
    except OSError:
        return None


def operational_frame(repo_root: Path, geom: dict[str, Any], ros_frame: str) -> ExistingValue | None:
    """Current pose of a frame in an integrated repository. `xyz`/`rpy` are the NOMINAL (CAD) values
    the comparison uses; when a calibration exists the active (calibrated) pose is reported alongside."""
    entry = (geom.get("frames") or {}).get(ros_frame)
    locator = f"frames.{ros_frame}"
    if entry is None:
        return None
    line = _yaml_text_line(repo_root, OPERATIONAL_GEOMETRY, locator)
    if entry.get("xyz") is None or entry.get("rpy") is None:
        return ExistingValue(None, OPERATIONAL_GEOMETRY, line, locator, "operational_geometry",
                             unresolved=f"{locator} has no xyz/rpy (status {entry.get('status')!r})")
    calibrated = entry.get("calibration") is not None
    nominal = entry.get("cad_nominal") if calibrated and entry.get("cad_nominal") else {"xyz": entry["xyz"], "rpy": entry["rpy"]}
    value = {"xyz": [float(v) for v in nominal["xyz"]], "rpy": [float(v) for v in nominal["rpy"]], "parent": entry.get("parent"),
             "joint": entry.get("joint"), "calibrated": calibrated, "active_xyz": entry["xyz"], "active_rpy": entry["rpy"],
             "status": entry.get("status")}
    return ExistingValue(value, OPERATIONAL_GEOMETRY, line, locator, "operational_geometry")


def operational_value(repo_root: Path, geom: dict[str, Any], dotted: str) -> ExistingValue:
    value: Any = geom
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            return ExistingValue(None, OPERATIONAL_GEOMETRY, None, dotted, "operational_geometry",
                                 unresolved=f"{dotted} not present in the operational geometry")
        value = value[part]
    if value is None:
        return ExistingValue(None, OPERATIONAL_GEOMETRY, _yaml_text_line(repo_root, OPERATIONAL_GEOMETRY, dotted), dotted,
                             "operational_geometry", unresolved=f"{dotted} is null")
    return ExistingValue(value, OPERATIONAL_GEOMETRY, _yaml_text_line(repo_root, OPERATIONAL_GEOMETRY, dotted), dotted, "operational_geometry")


def frame_pose(repo_root: Path, existing: dict[str, Any]) -> ExistingValue | None:
    """Existing pose for a frame_mapping `existing` locator in a LEGACY repository -> {'xyz','rpy','parent',...}.
    Expressions outside the restricted evaluator yield an explicit unresolved value, not an exception."""
    kind, rel = existing.get("kind"), existing.get("file")
    if not rel or not (repo_root / rel).is_file():
        return None
    xf = XacroFile(repo_root, rel)
    try:
        return _legacy_frame_pose(xf, existing, rel)
    except (ValueError, SyntaxError, KeyError, TypeError) as exc:
        return ExistingValue(None, rel, None, str(existing.get("joint") or existing.get("macro")), unresolved=f"{type(exc).__name__}: {exc}")


def _legacy_frame_pose(xf: "XacroFile", existing: dict[str, Any], rel: str) -> ExistingValue | None:
    kind = existing.get("kind")
    if kind == "xacro_joint":
        joint = xf.joint(existing["joint"])
        if joint is None:
            return None
        pose = _origin(joint, xf.props) or {}
        parent = joint.find("parent")
        axis = joint.find("axis")
        pose.update({"parent": parent.get("link") if parent is not None else None,
                     "axis": numbers(axis.get("xyz"), xf.props) if axis is not None else None,
                     "type": joint.get("type")})
        return ExistingValue(pose, rel, xf.line_of(rf'<joint\s+name="{re.escape(existing["joint"])}"'), f"joint {existing['joint']}")
    if kind == "xacro_macro_origin":
        call = xf.macro_call(existing["macro"])
        if call is None:
            return None
        pose = _origin(call, xf.props) or {}
        pose["parent"] = call.get("parent")
        return ExistingValue(pose, rel, xf.line_of(rf"<xacro:{re.escape(existing['macro'])}\b"), f"xacro:{existing['macro']} origin")
    return None


def parameter_value(repo_root: Path, loc: dict[str, Any]) -> ExistingValue | None:
    """Value at a locator; None when the locator does not exist; an unresolved value (with diagnostic)
    when it exists but cannot be evaluated."""
    try:
        return _parameter_value(repo_root, loc)
    except (ValueError, SyntaxError, KeyError, TypeError) as exc:
        return ExistingValue(None, str(loc.get("file")), None, str(loc.get("key") or loc.get("link")), loc.get("role", "operational"),
                             unresolved=f"{type(exc).__name__}: {exc}")


def _parameter_value(repo_root: Path, loc: dict[str, Any]) -> ExistingValue | None:
    kind, rel = loc.get("kind"), loc.get("file")
    if not rel or not (repo_root / rel).is_file():
        return None
    role = loc.get("role", "operational")
    if kind == "yaml_key":
        text = (repo_root / rel).read_text(encoding="utf-8")
        data = yaml.safe_load(text)
        value: Any = data
        for part in str(loc["key"]).split("."):
            if not isinstance(value, dict) or part not in value:
                return None
            value = value[part]
        leaf = str(loc["key"]).split(".")[-1]
        line = _yaml_key_line(text, str(loc["key"]))
        return ExistingValue(value, rel, line, f"{loc['key']}", role)
    xf = XacroFile(repo_root, rel)
    link = xf.link(loc.get("link", ""))
    if link is None:
        return None
    line = xf.line_of(rf'<link\s+name="{re.escape(loc["link"])}"')
    if kind == "xacro_link_geometry":
        el = link.find(f"{loc['element']}/geometry/{loc['shape']}")
        if el is None or el.get(loc["attribute"]) is None:
            return None
        vals = numbers(el.get(loc["attribute"]), xf.props)
        value = vals[0] if vals and len(vals) == 1 else vals
        return ExistingValue(value, rel, line, f"link {loc['link']} {loc['element']} {loc['shape']}.{loc['attribute']}", role)
    if kind == "xacro_link_origin":
        origin = link.find(f"{loc['element']}/origin")
        vals = numbers(origin.get("xyz") if origin is not None else "0 0 0", xf.props)
        return ExistingValue(vals, rel, line, f"link {loc['link']} {loc['element']} origin xyz", role)
    if kind == "xacro_link_inertial":
        for child in link:
            if child.tag.startswith(_X) and child.tag[len(_X):].startswith("inertial_"):
                vals = numbers(child.get("mass"), xf.props)
                return ExistingValue(vals[0] if vals else None, rel, line, f"link {loc['link']} {child.tag[len(_X):]} mass", role)
        return None
    return None


def _yaml_key_line(text: str, dotted: str) -> int | None:
    """Line of the leaf key, searching for each path component in order (indentation-aware enough)."""
    pos = 0
    for part in dotted.split("."):
        match = re.compile(rf"^\s*{re.escape(part)}\s*:", re.M).search(text, pos)
        if not match:
            return None
        pos = match.end()
    return text.count("\n", 0, pos) + 1


def existing_parameters(repo_root: Path, config_existing: dict[str, Any], operational: dict[str, Any] | None = None
                        ) -> dict[str, list[ExistingValue]]:
    """Legacy: every configured locator. Integrated: the `operational` geometry path plus ROS parameter
    files (yaml_key); xacro locators are superseded (the xacro reads geometry.yaml) and `legacy_only`
    parameters do not apply."""
    out: dict[str, list[ExistingValue]] = {}
    for entry in config_existing.get("parameters") or []:
        values = []
        if operational is not None:
            if entry.get("legacy_only"):
                out[entry["id"]] = []
                continue
            if entry.get("operational"):
                values.append(operational_value(repo_root, operational, str(entry["operational"])))
            locs = [loc for loc in entry.get("locations") or [] if loc.get("kind") == "yaml_key" and not loc.get("legacy_only")]
        else:
            if entry.get("integrated_only"):
                out[entry["id"]] = []
                continue
            locs = list(entry.get("locations") or [])
        for loc in locs:
            val = parameter_value(repo_root, loc)
            if val is not None:
                values.append(val)
        out[entry["id"]] = values
    return out
