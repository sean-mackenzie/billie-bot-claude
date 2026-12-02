#!/usr/bin/env python3
"""Two-tier CAD-to-ROS baseline guard (EBR corrective action T06; EBR-00 Finding #3, Option C+).

Verifies the approved CAD-to-ROS operational files against the owner-created baseline anchor
(an annotated Git tag). Policy: tools/validation/cad_baseline_policy.yaml.

  Tier 1 (pure CAD/generated)  whole-file SHA-256 in every mode.
  Tier 2 (geometry + software) byte-identical in `ebr-strict`; in `phase-minus-1` only the
                               protected geometry fields must be unchanged (semantic check).

Trust model. All reference values come from Git objects at the pinned anchor commit:
  * the anchored approval record;
  * the anchored file contents;
  * the anchored robot description, expanded with xacro.
None comes from the working tree. Changing a protected value together with its locally stored
expected value (approval_record.yaml, geometry.yaml, base_driver.yaml, ...) therefore fails.
The anchor pin is checked against the tag, so moving or recreating the tag fails. With
--base-ref, a change to the policy itself fails too. Limitations: README.md in this directory.

Exit status: 0 = all checks pass, 1 = at least one FAIL (including "cannot evaluate").
Dependencies: Python >= 3.9, PyYAML, xacro (pip), git.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import math
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

POLICY_REL = "tools/validation/cad_baseline_policy.yaml"
GUARD_REL = "tools/validation/cad_baseline_guard.py"
MODES = ("ebr-strict", "phase-minus-1")
TOL = 1e-9


class GuardError(Exception):
    """A check could not be evaluated (always reported as FAIL)."""


@dataclass
class Report:
    results: list[tuple[str, str, str]] = field(default_factory=list)

    def add(self, status: str, check: str, msg: str) -> None:
        self.results.append((status, check, msg))

    def ok(self, check: str, msg: str) -> None:
        self.add("PASS", check, msg)

    def fail(self, check: str, msg: str) -> None:
        self.add("FAIL", check, msg)

    def info(self, check: str, msg: str) -> None:
        self.add("INFO", check, msg)

    @property
    def failed(self) -> bool:
        return any(s == "FAIL" for s, _, _ in self.results)


# --------------------------------------------------------------------------------------- git
def git(repo: Path, *args: str, binary: bool = False) -> Any:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if proc.returncode != 0:
        raise GuardError(f"git {' '.join(args)} failed: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout if binary else proc.stdout.decode().strip()


def blob(repo: Path, commit: str, path: str) -> bytes:
    return git(repo, "cat-file", "blob", f"{commit}:{path}", binary=True)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def materialize(repo: Path, commit: str, path: str, dest: Path) -> Path:
    """Extract `path` at `commit` into dest (from Git objects, not the working tree)."""
    data = git(repo, "archive", "--format=tar", commit, path, binary=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        if hasattr(tarfile, "data_filter"):
            tf.extractall(dest, filter="data")
        else:  # Python < 3.12; the archive comes from this repository's own objects
            tf.extractall(dest)
    return dest / path


# ------------------------------------------------------------------------------------ policy
def load_policy(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise GuardError(f"policy file not found: {path}")
    pol = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key in ("schema_version", "enforced_mode", "anchor", "tier1", "tier2", "semantic"):
        if key not in pol:
            raise GuardError(f"policy is missing required key {key!r}")
    if pol["enforced_mode"] not in MODES:
        raise GuardError(f"policy enforced_mode {pol['enforced_mode']!r} not in {MODES}")
    return pol


def check_policy_vs_base(repo: Path, policy: dict[str, Any], base_ref: str, rep: Report) -> None:
    try:
        base_text = blob(repo, base_ref, POLICY_REL).decode()
    except GuardError:
        rep.info("GOV-01", f"no policy at base {base_ref} (policy introduced by this change); nothing to compare")
        return
    base = yaml.safe_load(base_text)
    changed = sorted(k for k in set(base) | set(policy) if base.get(k) != policy.get(k))
    if changed:
        rep.fail("GOV-01", f"policy differs from {base_ref} in {changed}: anchor, mode, inventory and protected-field "
                           "changes are governance actions that require explicit owner approval")
    else:
        rep.ok("GOV-01", f"policy unchanged relative to {base_ref}")
    try:
        if blob(repo, base_ref, GUARD_REL) != (repo / GUARD_REL).read_bytes():
            rep.info("GOV-02", f"guard script differs from {base_ref}: review the change to the checker itself")
    except (GuardError, FileNotFoundError):
        pass


# ------------------------------------------------------------------------------------ anchor
def verify_anchor(repo: Path, policy: dict[str, Any], rep: Report) -> dict[str, Any]:
    a = policy["anchor"]
    tag_ref = f"refs/tags/{a['tag']}"
    try:
        tag_obj = git(repo, "rev-parse", "--verify", tag_ref)
    except GuardError as exc:
        raise GuardError(f"anchor tag {a['tag']} not available (fetch tags; shallow clones cannot be evaluated): {exc}")
    if tag_obj != a["tag_object"]:
        rep.fail("ANC-01", f"tag {a['tag']} -> {tag_obj}, policy pins tag object {a['tag_object']} (tag moved or recreated)")
    elif git(repo, "cat-file", "-t", tag_obj) != "tag":
        rep.fail("ANC-01", f"{a['tag']} is not an annotated tag")
    else:
        rep.ok("ANC-01", f"anchor tag {a['tag']} = pinned annotated tag object {tag_obj[:12]}")
    peeled = git(repo, "rev-parse", f"{tag_ref}^{{commit}}")
    if peeled != a["commit"]:
        rep.fail("ANC-02", f"tag peels to {peeled}, policy pins commit {a['commit']}")
    else:
        rep.ok("ANC-02", f"anchor commit {peeled[:12]}")
    commit = a["commit"]  # every reference below is read at the PINNED commit

    rec_bytes = blob(repo, commit, a["approval_record"])
    record = yaml.safe_load(rec_bytes)
    if record.get("approval_sha256") != a["approval_sha256"]:
        rep.fail("ANC-03", f"anchored approval record approval_sha256 {record.get('approval_sha256')} != pinned {a['approval_sha256']}")
    else:
        rep.ok("ANC-03", f"anchored approval record approval_sha256 {a['approval_sha256'][:12]}… matches the pin")

    rec_paths = {f["path"]: f["result_sha256"] for f in record.get("files", [])}
    tier1, tier2 = list(policy["tier1"]), list(policy["tier2"])
    inv = set(tier1) | set(tier2)
    if set(tier1) & set(tier2) or len(inv) != len(tier1) + len(tier2):
        rep.fail("ANC-04", "tier1/tier2 overlap or contain duplicates")
    elif inv != set(rec_paths):
        rep.fail("ANC-04", f"protected inventory != anchored approval record: missing {sorted(set(rec_paths) - inv)}, "
                           f"extra {sorted(inv - set(rec_paths))}")
    else:
        rep.ok("ANC-04", f"inventory = anchored approval record ({len(tier1)} Tier 1 + {len(tier2)} Tier 2 = {len(inv)} files)")

    bad = [p for p, h in rec_paths.items() if sha256(blob(repo, commit, p)) != h]
    if bad:
        rep.fail("ANC-05", f"anchored approval record does not match the anchored files: {bad}")
    else:
        rep.ok("ANC-05", "anchored approval record is self-consistent with the anchored file contents")

    wt = repo / a["approval_record"]
    if not wt.is_file():
        rep.fail("ANC-06", f"approval record missing from the working tree: {a['approval_record']}")
    elif wt.read_bytes() != rec_bytes:
        rep.fail("ANC-06", "working-tree approval record differs from the anchor (approval reference altered)")
    else:
        rep.ok("ANC-06", "working-tree approval record identical to the anchor")
    return rec_paths


# ------------------------------------------------------------------------------------ hashes
def check_hashes(repo: Path, paths: list[str], record: dict[str, str], rep: Report, check_id: str, label: str) -> None:
    bad, missing = [], []
    for p in paths:
        f = repo / p
        if not f.is_file():
            missing.append(p)
        elif sha256(f.read_bytes()) != record.get(p):
            bad.append(p)
    if missing or bad:
        rep.fail(check_id, f"{label}: changed {bad}; missing {missing}")
    else:
        rep.ok(check_id, f"{label}: {len(paths)}/{len(paths)} files byte-identical to the anchor")


# ------------------------------------------------------------------------------- comparisons
def diff(a: Any, b: Any, path: str = "") -> list[str]:
    """Structural diff with float tolerance; returns human-readable differences."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            if k not in b:
                out.append(f"{path}/{k}: missing in working tree (anchor: {a[k]!r})")
            elif k not in a:
                out.append(f"{path}/{k}: added in working tree ({b[k]!r})")
            else:
                out += diff(a[k], b[k], f"{path}/{k}")
        return out
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} -> {len(b)} ({a!r} -> {b!r})"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff(x, y, f"{path}[{i}]")
        return out
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return [] if math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=TOL) else [f"{path}: {a!r} -> {b!r}"]
    return [] if a == b else [f"{path}: {a!r} -> {b!r}"]


def _num(v: Any) -> Any:
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


# --------------------------------------------------------------------- semantic: base_driver
def base_driver_fields(text: str, spec: dict[str, Any]) -> dict[str, Any]:
    doc = yaml.safe_load(text) or {}
    params = ((doc.get(spec["node"]) or {}).get("ros__parameters")) or {}
    out: dict[str, Any] = {}
    for k in spec["numeric"]:
        out[k] = _num(params[k]) if k in params else "<MISSING>"
    for k in spec["exact"]:
        out[k] = params.get(k, "<MISSING>")
    return out


def check_base_driver(repo: Path, commit: str, spec: dict[str, Any], rep: Report) -> None:
    anchored = base_driver_fields(blob(repo, commit, spec["path"]).decode(), spec)
    geom = yaml.safe_load(blob(repo, commit, "billiebot_ws/src/billiebot_description/config/geometry.yaml"))
    drive = geom.get("drive_geometry") or {}
    for k in spec["numeric"]:
        nominal = (drive.get(k) or {}).get("value")
        if nominal is None or not math.isclose(float(anchored[k]), float(nominal), abs_tol=TOL):
            rep.fail("T2-BASE-00", f"anchor inconsistency: base_driver {k}={anchored[k]} vs geometry.yaml nominal {nominal}")
    wt = repo / spec["path"]
    if not wt.is_file():
        rep.fail("T2-BASE", f"{spec['path']} missing from the working tree")
        return
    current = base_driver_fields(wt.read_text(encoding="utf-8"), spec)
    missing = [k for k, v in current.items() if v == "<MISSING>"]
    d = diff(anchored, current, "base_driver")
    if missing:
        rep.fail("T2-BASE", f"protected field(s) missing: {missing}")
    if d and not missing:
        rep.fail("T2-BASE", "protected drive geometry / frame ids changed: " + "; ".join(d))
    if not d:
        rep.ok("T2-BASE", f"base_driver.yaml protected fields unchanged {sorted(anchored)}")


# --------------------------------------------------------------------------- semantic: nav2
def _polygon(v: Any) -> Any:
    try:
        pts = yaml.safe_load(v) if isinstance(v, str) else v
        return [[float(x) for x in p] for p in pts]
    except Exception:
        return f"<UNPARSEABLE {v!r}>"


def nav2_fields(text: str, spec: dict[str, Any]) -> dict[str, Any]:
    doc = yaml.safe_load(text) or {}
    out: dict[str, Any] = {}
    for cm in spec["costmaps"]:
        p = (((doc.get(cm) or {}).get(cm) or {}).get("ros__parameters")) or {}
        for k in spec["polygon"]:
            out[f"{cm}.{k}"] = _polygon(p[k]) if k in p else "<MISSING>"
        for k in spec["numeric"]:
            out[f"{cm}.{k}"] = _num(p[k]) if k in p else "<MISSING>"
        for k in spec["exact"]:
            out[f"{cm}.{k}"] = p.get(k, "<MISSING>")
        for k in spec["absent"]:
            out[f"{cm}.{k}.present"] = k in p
    ctrl = (((doc.get("controller_server") or {}).get("ros__parameters")) or {}).get(spec["controller_plugin"]) or {}
    critics = ctrl.get("critics")
    if critics is None:
        out["critics"] = "<MISSING>"
    else:
        out["critics.required_present"] = {c: c in critics for c in spec["critics_required"]}
        out["critics.forbidden_present"] = {c: c in critics for c in spec["critics_forbidden"]}
    return out


def check_nav2(repo: Path, commit: str, spec: dict[str, Any], rep: Report) -> None:
    anchored = nav2_fields(blob(repo, commit, spec["path"]).decode(), spec)
    if any(v == "<MISSING>" for v in anchored.values()):
        rep.fail("T2-NAV", f"cannot evaluate: anchored nav2_params.yaml lacks protected fields {anchored}")
        return
    wt = repo / spec["path"]
    if not wt.is_file():
        rep.fail("T2-NAV", f"{spec['path']} missing from the working tree")
        return
    current = nav2_fields(wt.read_text(encoding="utf-8"), spec)
    missing = [k for k, v in current.items() if v == "<MISSING>" or (isinstance(v, str) and v.startswith("<UNPARSEABLE"))]
    d = diff(anchored, current, "nav2")
    if missing:
        rep.fail("T2-NAV", f"protected field(s) missing or unparseable: {missing}")
    if d and not missing:
        rep.fail("T2-NAV", "protected navigation geometry changed: " + "; ".join(d))
    if not d:
        rep.ok("T2-NAV", "nav2_params.yaml footprint, padding, robot_radius retirement, frames and footprint critic unchanged")


# -------------------------------------------------------------------------- semantic: launch
def _call_name(func: ast.AST) -> str:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ast.unparse(func)


def _call_label(call: ast.Call) -> str:
    name = _call_name(call.func)
    first = call.args[0] if call.args else None
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return f"{name}({first.value!r})"
    for kw in call.keywords:
        if kw.arg in ("executable", "name") and isinstance(kw.value, ast.Constant):
            return f"{name}({kw.arg}={kw.value.value!r})"
    return f"{name}(...)"


def launch_facts(text: str, keys: list[str], executables: list[str]) -> list[str]:
    """Geometry-relevant launch facts, extracted from the AST (not by text matching)."""
    tree = ast.parse(text)
    parent: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[child] = node

    def enclosing_call(node: ast.AST) -> str:
        cur = parent.get(node)
        while cur is not None and not isinstance(cur, ast.Call):
            cur = parent.get(cur)
        return _call_label(cur) if cur is not None else "<module>"

    keyset = set(keys)
    facts: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name == "DeclareLaunchArgument" and node.args and isinstance(node.args[0], ast.Constant) \
                    and node.args[0].value in keyset:
                default = next((ast.unparse(k.value) for k in node.keywords if k.arg == "default_value"), "<none>")
                facts.append(f"declare {node.args[0].value} default={default}")
            if name == "Node":
                exe = next((k.value.value for k in node.keywords if k.arg == "executable" and isinstance(k.value, ast.Constant)), None)
                if exe in executables:
                    pkg = next((ast.unparse(k.value) for k in node.keywords if k.arg == "package"), "?")
                    facts.append(f"node {exe} (package={pkg}) present")
            if name == "Command":
                facts.append(f"command in {enclosing_call(node)}: {ast.unparse(node)}")
            for kw in node.keywords:
                if kw.arg == "condition":
                    src = ast.unparse(kw.value)
                    if any(k in src for k in keyset):
                        facts.append(f"condition on {_call_label(node)}: {src}")
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value in keyset:
                    facts.append(f"param {k.value} in {enclosing_call(node)} = {ast.unparse(v)}")
    return sorted(facts)


def description_launch_defaults(text: str) -> dict[str, str]:
    """xacro args passed by description.launch.py -> their DeclareLaunchArgument default values."""
    tree = ast.parse(text)
    var_to_cfg: dict[str, str] = {}
    defaults: dict[str, str] = {}
    command: list[ast.AST] | None = None
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and _call_name(node.value.func) == "LaunchConfiguration":
            arg = node.value.args[0]
            for t in node.targets:
                if isinstance(t, ast.Name) and isinstance(arg, ast.Constant):
                    var_to_cfg[t.id] = arg.value
        if isinstance(node, ast.Call) and _call_name(node.func) == "DeclareLaunchArgument" and node.args:
            dv = next((k.value for k in node.keywords if k.arg == "default_value"), None)
            if isinstance(node.args[0], ast.Constant) and isinstance(dv, ast.Constant):
                defaults[node.args[0].value] = str(dv.value)
        if isinstance(node, ast.Call) and _call_name(node.func) == "Command" and node.args and isinstance(node.args[0], ast.List):
            command = node.args[0].elts
    if command is None:
        raise GuardError("description.launch.py: robot_description Command([...]) not found")
    out: dict[str, str] = {}
    for prev, cur in zip(command, command[1:]):
        if isinstance(prev, ast.Constant) and isinstance(prev.value, str) and prev.value.endswith(":="):
            xarg = prev.value.strip().removesuffix(":=")
            cfg = var_to_cfg.get(cur.id) if isinstance(cur, ast.Name) else None
            if cfg is None or cfg not in defaults:
                raise GuardError(f"description.launch.py: cannot resolve the default for xacro arg {xarg!r}")
            out[xarg] = defaults[cfg]
    if not out:
        raise GuardError("description.launch.py: no xacro arguments found in the robot_description command")
    return out


def check_launch(repo: Path, commit: str, spec: dict[str, Any], rep: Report) -> None:
    for path in spec["files"]:
        anchored = launch_facts(blob(repo, commit, path).decode(), spec["geometry_keys"], spec["geometry_executables"])
        if not anchored:
            rep.fail("T2-LAUNCH", f"cannot evaluate: no geometry facts extracted from anchored {path}")
            continue
        wt = repo / path
        if not wt.is_file():
            rep.fail("T2-LAUNCH", f"{path} missing from the working tree")
            continue
        try:
            current = launch_facts(wt.read_text(encoding="utf-8"), spec["geometry_keys"], spec["geometry_executables"])
        except SyntaxError as exc:
            rep.fail("T2-LAUNCH", f"{path}: cannot parse ({exc})")
            continue
        lost = [f for f in anchored if f not in current]
        new = [f for f in current if f not in anchored]
        if lost or new:
            rep.fail("T2-LAUNCH", f"{Path(path).name}: protected launch geometry changed; missing/altered {lost}; new {new}")
        else:
            rep.ok("T2-LAUNCH", f"{Path(path).name}: {len(anchored)} geometry facts unchanged")


# ---------------------------------------------------------------------------- semantic: URDF
def _floats(s: str | None) -> list[float] | None:
    return None if s is None else [float(v) for v in s.split()]


def _origin(el: ET.Element | None) -> dict[str, Any]:
    if el is None:
        return {"xyz": [0.0, 0.0, 0.0], "rpy": [0.0, 0.0, 0.0]}
    return {"xyz": _floats(el.get("xyz", "0 0 0")), "rpy": _floats(el.get("rpy", "0 0 0"))}


def _geometry(el: ET.Element | None) -> Any:
    if el is None or len(el) == 0:
        return None
    g = el[0]
    return {"type": g.tag, **{k: (_floats(v) if k in ("size", "scale") else _num(v)) for k, v in sorted(g.attrib.items())}}


def _canon_xml(el: ET.Element) -> str:
    for e in el.iter():
        e.text = (e.text or "").strip() or None
        e.tail = None
        e.attrib = dict(sorted(e.attrib.items()))
    return ET.tostring(el, encoding="unicode")


def urdf_model(xml_text: str) -> dict[str, Any]:
    root = ET.fromstring(xml_text)
    links: dict[str, Any] = {}
    for lk in root.findall("link"):
        name = lk.get("name")
        if name in links:
            raise GuardError(f"duplicate link {name}")
        inertial = lk.find("inertial")
        inert = None
        if inertial is not None:
            m = inertial.find("mass")
            i = inertial.find("inertia")
            inert = {"mass": _num(m.get("value")) if m is not None else None, "origin": _origin(inertial.find("origin")),
                     "inertia": {k: _num(v) for k, v in sorted(i.attrib.items())} if i is not None else None}
        links[name] = {
            "inertial": inert,
            "collision": sorted(({"origin": _origin(c.find("origin")), "geometry": _geometry(c.find("geometry"))}
                                 for c in lk.findall("collision")), key=lambda d: json.dumps(d, sort_keys=True)),
            "visual_geometry": sorted(({"origin": _origin(v.find("origin")), "geometry": _geometry(v.find("geometry"))}
                                       for v in lk.findall("visual")), key=lambda d: json.dumps(d, sort_keys=True)),
        }
    joints: dict[str, Any] = {}
    for j in root.findall("joint"):
        name = j.get("name")
        if name in joints:
            raise GuardError(f"duplicate joint {name}")
        axis, limit = j.find("axis"), j.find("limit")
        joints[name] = {"type": j.get("type"), "parent": j.find("parent").get("link"), "child": j.find("child").get("link"),
                        "origin": _origin(j.find("origin")), "axis": _floats(axis.get("xyz")) if axis is not None else None,
                        "limit": {k: _num(v) for k, v in sorted(limit.attrib.items())} if limit is not None else None}
    gazebo = sorted(_canon_xml(g) for g in root.findall("gazebo"))
    return {"links": links, "joints": joints, "gazebo": gazebo}


FIND_TOKEN = "$(find billiebot_description)"


def prepare_package(src: Path, dest: Path) -> Path:
    """Copy a description package and resolve `$(find billiebot_description)` to the copy itself.

    Nothing (geometry_file, legacy_noir_file, ...) is forced through xacro mappings, so the expansion
    follows whatever files the xacro defaults reference, as robot_state_publisher would. Any other
    `$(find ...)` stays unresolved and makes the expansion fail (reported as cannot-evaluate)."""
    import shutil

    shutil.copytree(src, dest)
    for f in dest.rglob("*"):
        if f.is_file() and f.suffix in (".xacro", ".urdf"):
            text = f.read_text(encoding="utf-8")
            if FIND_TOKEN in text:
                f.write_text(text.replace(FIND_TOKEN, str(dest)), encoding="utf-8")
    return dest


def _expand(entry: Path, pkg: Path, args: dict[str, str]) -> str:
    try:
        import xacro
    except ImportError as exc:
        raise GuardError("the `xacro` Python package is required for the URDF semantic check (pip install xacro)") from exc
    # Normalize the temporary package location (e.g. in mesh URIs) so the two trees are comparable.
    return xacro.process_file(str(entry), mappings=dict(args)).toxml().replace(str(pkg), "<billiebot_description>")


def check_urdf(repo: Path, commit: str, spec: dict[str, Any], rep: Report) -> None:
    rel_entry = Path(spec["entry"]).relative_to(spec["description_package"])
    with tempfile.TemporaryDirectory(prefix="cad_guard_") as td:
        anchored_pkg = prepare_package(materialize(repo, commit, spec["description_package"], Path(td) / "a"), Path(td) / "anchor_pkg")
        if not (repo / spec["description_package"]).is_dir():
            rep.fail("T2-URDF", f"{spec['description_package']} missing from the working tree")
            return
        wt_pkg = prepare_package(repo / spec["description_package"], Path(td) / "working_pkg")
        a_defaults = description_launch_defaults(blob(repo, commit, spec["description_launch"]).decode())
        wt_launch = repo / spec["description_launch"]
        if not wt_launch.is_file():
            rep.fail("T2-URDF", f"{spec['description_launch']} missing from the working tree")
            return
        w_defaults = description_launch_defaults(wt_launch.read_text(encoding="utf-8"))
        for set_name, extra in spec["arg_sets"].items():
            a_args = {**(a_defaults if set_name == "launch_defaults" else {}), **extra}
            w_args = {**(w_defaults if set_name == "launch_defaults" else {}), **extra}
            a_model = urdf_model(_expand(anchored_pkg / rel_entry, anchored_pkg, a_args))
            try:
                w_model = urdf_model(_expand(wt_pkg / rel_entry, wt_pkg, w_args))
            except Exception as exc:  # xacro error, missing file, malformed XML: cannot be evaluated
                rep.fail("T2-URDF", f"[{set_name}] working-tree robot description cannot be expanded: {exc}")
                continue
            d = diff(a_model, w_model, f"[{set_name}]")
            if d:
                shown = "; ".join(d[:12]) + (f"; ... (+{len(d) - 12} more)" if len(d) > 12 else "")
                rep.fail("T2-URDF", f"expanded robot description differs: {shown}")
            else:
                rep.ok("T2-URDF", f"[{set_name}] expanded URDF identical in geometry "
                                  f"({len(a_model['links'])} links, {len(a_model['joints'])} joints, {len(a_model['gazebo'])} gazebo blocks)")


# ---------------------------------------------------------------------------------------- run
def run(repo: Path, policy_path: Path, mode: str | None, base_ref: str | None) -> tuple[Report, str]:
    rep = Report()
    try:
        policy = load_policy(policy_path)
    except GuardError as exc:
        rep.fail("POL-01", str(exc))
        return rep, mode or "?"
    mode = mode or policy["enforced_mode"]
    if mode not in MODES:
        rep.fail("POL-01", f"unknown mode {mode!r}")
        return rep, mode
    rep.info("POL-01", f"mode {mode} (policy enforced_mode: {policy['enforced_mode']})")
    if base_ref:
        try:
            check_policy_vs_base(repo, policy, base_ref, rep)
        except GuardError as exc:
            rep.fail("GOV-01", f"cannot evaluate: {exc}")
    try:
        record = verify_anchor(repo, policy, rep)
    except GuardError as exc:
        rep.fail("ANC-00", f"cannot evaluate the anchor: {exc}")
        return rep, mode
    commit = policy["anchor"]["commit"]
    check_hashes(repo, policy["tier1"], record, rep, "T1-HASH", "Tier 1 whole-file")
    if mode == "ebr-strict":
        check_hashes(repo, policy["tier2"], record, rep, "T2-HASH", "Tier 2 whole-file (ebr-strict)")
    else:
        changed = [p for p in policy["tier2"] if (repo / p).is_file() and sha256((repo / p).read_bytes()) != record.get(p)]
        rep.info("T2-HASH", f"phase-minus-1: Tier 2 files with non-identical bytes (allowed if semantics pass): {changed}")
    sem = policy["semantic"]
    for fn, key, check_id in ((check_base_driver, "base_driver", "T2-BASE"), (check_nav2, "nav2", "T2-NAV"),
                              (check_launch, "launch", "T2-LAUNCH"), (check_urdf, "urdf", "T2-URDF")):
        try:
            fn(repo, commit, sem[key], rep)
        except (GuardError, KeyError, ValueError, TypeError, AttributeError, yaml.YAMLError, ET.ParseError, SyntaxError) as exc:
            rep.fail(check_id, f"cannot evaluate: {type(exc).__name__}: {exc}")
    return rep, mode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--policy", type=Path, default=None, help=f"default: <repo-root>/{POLICY_REL}")
    ap.add_argument("--mode", choices=MODES, default=None, help="override the policy's enforced_mode (for evaluation only)")
    ap.add_argument("--base-ref", default=None, help="fail if the policy differs from this ref (CI: the PR base)")
    ap.add_argument("--json", type=Path, default=None, help="write the results as JSON")
    args = ap.parse_args(argv)
    repo = args.repo_root.resolve()
    rep, mode = run(repo, args.policy or repo / POLICY_REL, args.mode, args.base_ref)
    for status, check, msg in rep.results:
        print(f"{status:4} {check:10} {msg}")
    verdict = "FAIL" if rep.failed else "PASS"
    print(f"cad-baseline-guard [{mode}]: {verdict}")
    if args.json:
        args.json.write_text(json.dumps({"mode": mode, "verdict": verdict,
                                         "results": [dict(zip(("status", "check", "message"), r)) for r in rep.results]}, indent=2))
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
