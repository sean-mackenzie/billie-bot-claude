"""Offline robot-description checks: expand the active and candidate xacro and verify the TF tree.

Uses the `xacro` Python package (optional dependency `.[ros]`). These checks do not replace
running `check_urdf` / robot_state_publisher in a ROS 2 Humble environment; the README lists the
commands for that, and the validation report marks the runtime checks NOT TESTED.
"""

from __future__ import annotations

import math
import shutil
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .validation import FAIL, NOT_TESTED, PASS, WARN, Check

# Candidate argument sets. `defaults` is the current hardware profile (NoIR excluded, IMU frame off);
# `legacy_noir_opt_in` exercises the retained NoIR legacy capability explicitly.
ARG_SETS: dict[str, dict[str, str]] = {
    "defaults": {},
    "all_sensors_and_imu": {"use_imu": "true"},
    "legacy_noir_opt_in": {"use_imu": "true", "use_noir": "true"},
    "no_sensors": {"use_lidar": "false", "use_oakd": "false", "use_noir": "false", "use_thermal": "false", "use_mic": "false", "use_imu": "false"},
    "sim": {"use_sim": "true"},
}
# The active description is compared with the candidate's legacy opt-in set (both contain every link).
ACTIVE_ARG_SETS: dict[str, dict[str, str]] = {
    "defaults": {},
    "all_sensors_and_imu": {"use_imu": "true", "use_noir": "true"},
    "no_sensors": ARG_SETS["no_sensors"],
}
NOIR_LINKS = ("noir_link", "noir_link_optical")


@dataclass
class Urdf:
    links: list[str]
    joints: dict[str, dict[str, Any]] = field(default_factory=dict)
    duplicate_links: list[str] = field(default_factory=list)
    duplicate_joints: list[str] = field(default_factory=list)


def xacro_available() -> bool:
    try:
        import xacro  # noqa: F401
    except Exception:  # pragma: no cover - environment dependent
        return False
    return True


def expand(xacro_file: Path, mappings: dict[str, str]) -> str:
    import xacro

    doc = xacro.process_file(str(xacro_file), mappings=dict(mappings))
    return doc.toxml()


def parse_urdf(xml_text: str) -> Urdf:
    root = ET.fromstring(xml_text)
    links = [lk.get("name") for lk in root.findall("link")]
    joints: dict[str, dict[str, Any]] = {}
    dup_j = []
    for j in root.findall("joint"):
        name = j.get("name")
        if name in joints:
            dup_j.append(name)
        origin = j.find("origin")
        axis = j.find("axis")
        joints[name] = {
            "type": j.get("type"),
            "parent": j.find("parent").get("link"),
            "child": j.find("child").get("link"),
            "xyz": [float(v) for v in (origin.get("xyz", "0 0 0") if origin is not None else "0 0 0").split()],
            "rpy": [float(v) for v in (origin.get("rpy", "0 0 0") if origin is not None else "0 0 0").split()],
            "axis": [float(v) for v in axis.get("xyz").split()] if axis is not None else None,
        }
    return Urdf(links=links, joints=joints, duplicate_links=sorted({n for n in links if links.count(n) > 1}), duplicate_joints=dup_j)


def tree_problems(u: Urdf, root_name: str = "base_link") -> list[str]:
    problems = []
    if u.duplicate_links:
        problems.append(f"duplicate links {u.duplicate_links}")
    if u.duplicate_joints:
        problems.append(f"duplicate joints {u.duplicate_joints}")
    link_set = set(u.links)
    parents: dict[str, list[str]] = {}
    for name, j in u.joints.items():
        if j["parent"] not in link_set or j["child"] not in link_set:
            problems.append(f"joint {name} references an undefined link")
        parents.setdefault(j["child"], []).append(j["parent"])
    roots = [lk for lk in u.links if lk not in parents]
    if roots != [root_name]:
        problems.append(f"expected single root {root_name!r}, found {roots}")
    multi = {c: p for c, p in parents.items() if len(p) > 1}
    if multi:
        problems.append(f"links with more than one parent: {multi}")
    for link in u.links:
        seen, cur = set(), link
        while cur in parents:
            if cur in seen:
                problems.append(f"cycle through {link}")
                break
            seen.add(cur)
            cur = parents[cur][0]
    return problems


def run_ros_checks(repo_root: Path, description_pkg: Path, overlay_dir: Path, candidate_text: str, frame_ids_used: list[str],
                   urdf_out: dict[str, str] | None = None) -> list[Check]:
    """Expand active and candidate descriptions and check them. Expanded candidate URDFs are
    returned through `urdf_out` (arg-set name -> URDF XML) for the inertial / collision checks."""
    checks: list[Check] = []
    if not xacro_available():
        checks.append(Check("ROS-01", "ROS integration", "Expand active and candidate robot descriptions", NOT_TESTED,
                            "Python package `xacro` not installed (pip install -e '.[ros]'); run the ROS 2 commands in the README instead."))
        return checks
    import yaml

    geometry = yaml.safe_load(candidate_text)
    active: dict[str, Urdf] = {}
    try:
        for name, args in ACTIVE_ARG_SETS.items():
            active[name] = parse_urdf(expand(description_pkg / "urdf" / "billiebot.urdf.xacro", args))
        checks.append(Check("ROS-01", "ROS integration", "Active robot description expands (baseline)", PASS,
                            f"expanded with arg sets {list(ACTIVE_ARG_SETS)}; defaults: {len(active['defaults'].links)} links, {len(active['defaults'].joints)} joints"))
    except Exception as exc:  # noqa: BLE001 - report any xacro failure
        checks.append(Check("ROS-01", "ROS integration", "Active robot description expands (baseline)", FAIL, f"{type(exc).__name__}: {exc}"))

    with tempfile.TemporaryDirectory(prefix="billiebot_candidate_") as tmp:
        pkg = Path(tmp) / "billiebot_description"
        shutil.copytree(description_pkg, pkg, ignore=shutil.ignore_patterns("build", "install", "log"))
        for src in (overlay_dir / "billiebot_description").rglob("*"):
            if src.is_file():
                dst = pkg / src.relative_to(overlay_dir / "billiebot_description")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        (pkg / "config").mkdir(exist_ok=True)
        geom_path = pkg / "config" / "geometry.yaml"
        geom_path.write_text(candidate_text, encoding="utf-8")
        cand: dict[str, Urdf] = {}
        texts: dict[str, str] = {}
        try:
            for name, args in ARG_SETS.items():
                texts[name] = expand(pkg / "urdf" / "billiebot.urdf.xacro",
                                     {**args, "geometry_file": str(geom_path),
                                      "legacy_noir_file": str(pkg / "config" / "legacy" / "noir_camera.yaml")})
                cand[name] = parse_urdf(texts[name])
            if urdf_out is not None:
                urdf_out.update(texts)
            checks.append(Check("ROS-02", "ROS integration", "Candidate robot description expands from geometry.yaml", PASS,
                                f"expanded with arg sets {list(ARG_SETS)}; defaults: {len(cand['defaults'].links)} links, {len(cand['defaults'].joints)} joints"))
        except Exception as exc:  # noqa: BLE001
            checks.append(Check("ROS-02", "ROS integration", "Candidate robot description expands from geometry.yaml", FAIL, f"{type(exc).__name__}: {exc}"))
            return checks

    probs = {name: tree_problems(u) for name, u in cand.items()}
    bad = {k: v for k, v in probs.items() if v}
    checks.append(Check("ROS-03", "ROS integration", "Candidate TF tree: unique names, single root base_link, exactly one parent per link, no cycles",
                        FAIL if bad else PASS, "; ".join(f"{k}: {v}" for k, v in bad.items()) if bad else "all arg sets valid"))
    if active:
        a_all, c_all = active["all_sensors_and_imu"], cand["legacy_noir_opt_in"]
        missing_links = sorted(set(a_all.links) - set(c_all.links))
        missing_joints = sorted(set(a_all.joints) - set(c_all.joints))
        added = sorted(set(c_all.links) - set(a_all.links))
        changed_axes = [j for j, v in a_all.joints.items() if j in c_all.joints and v["axis"] != c_all.joints[j]["axis"]]
        changed_parent = [j for j, v in a_all.joints.items()
                          if j in c_all.joints and (v["parent"], v["child"]) != (c_all.joints[j]["parent"], c_all.joints[j]["child"])]
        ok = not (missing_links or missing_joints or changed_axes or changed_parent)
        checks.append(Check("ROS-04", "ROS integration", "Candidate (all use_* incl. legacy NoIR opt-in) preserves every existing link, joint, joint axis and parent/child pair",
                            PASS if ok else FAIL,
                            f"added links {added}" + (f"; missing links {missing_links}" if missing_links else "")
                            + (f"; missing joints {missing_joints}" if missing_joints else "")
                            + (f"; changed axes {changed_axes}" if changed_axes else "") + (f"; changed parent/child {changed_parent}" if changed_parent else "")))
    full = cand["all_sensors_and_imu"]
    mismatches = []
    for name, entry in (geometry.get("frames") or {}).items():
        joint = entry.get("joint")
        if not joint or entry.get("urdf") not in ("consumed", "new") or joint not in full.joints:
            continue
        j = full.joints[joint]
        if entry.get("xyz") is None:
            continue
        dx = float(np.max(np.abs(np.asarray(j["xyz"]) - np.asarray(entry["xyz"]))))
        from .transforms import rotation_angle_between, rpy_to_matrix
        dr = rotation_angle_between(rpy_to_matrix(*j["rpy"]), rpy_to_matrix(*entry["rpy"]))
        if dx > 1e-9 or dr > 1e-9 or j["parent"] != entry["parent"]:
            mismatches.append(f"{joint}: dxyz {dx:.2e} m, drot {math.degrees(dr):.2e} deg, parent {j['parent']} vs {entry['parent']}")
    checks.append(Check("ROS-05", "ROS integration", "Candidate URDF joint origins equal geometry.yaml (no double transform)",
                        FAIL if mismatches else PASS, "; ".join(mismatches) if mismatches else "all consumed frames match exactly"))
    missing_ids = sorted(set(frame_ids_used) - set(full.links))
    checks.append(Check("ROS-06", "ROS integration", "Frame IDs stamped by sensor nodes exist in the candidate URDF",
                        FAIL if missing_ids else PASS, f"missing {missing_ids}" if missing_ids else f"present: {sorted(frame_ids_used)}"))
    no_sensors = cand["no_sensors"]
    leaked = [lk for lk in no_sensors.links if lk in ("laser_frame", "oakd_link", "noir_link", "thermal_link", "mic_link", "imu_link")]
    checks.append(Check("ROS-07", "ROS integration", "use_* arguments still gate sensor links", FAIL if leaked else PASS,
                        f"sensor links present with all use_*:=false: {leaked}" if leaked else "no sensor links when all sensors disabled"))
    # ---- Hardware profile: NoIR excluded by default, legacy opt-in isolated -------------------
    in_default = [lk for lk in NOIR_LINKS if lk in cand["defaults"].links or lk in cand["all_sensors_and_imu"].links]
    in_geom = [lk for lk in NOIR_LINKS if lk in (geometry.get("frames") or {})]
    legacy = cand["legacy_noir_opt_in"]
    legacy_ok = all(lk in legacy.links for lk in NOIR_LINKS)
    legacy_pose = legacy.joints.get("noir_joint", {}).get("xyz")
    ok = not in_default and not in_geom and legacy_ok
    checks.append(Check("ROS-09", "Hardware profile", "NoIR excluded from the current profile; legacy opt-in isolated and functional",
                        PASS if ok else FAIL,
                        (f"NoIR links in default descriptions: {in_default}; " if in_default else "no NoIR links with default arguments; ")
                        + (f"NoIR frames in geometry.yaml: {in_geom}; " if in_geom else "geometry.yaml has no NoIR frame; ")
                        + (f"use_noir:=true adds {list(NOIR_LINKS)} at legacy pose {legacy_pose} from config/legacy/noir_camera.yaml"
                           if legacy_ok else "legacy opt-in (use_noir:=true) does not produce the NoIR frames")))
    checks.append(container_result(repo_root, overlay_dir, candidate_text))
    checks.append(launch_inventory_result(repo_root, overlay_dir, candidate_text))
    return checks


def launch_inventory_result(repo_root: Path, overlay_dir: Path, candidate_text: str) -> Check:
    """ROS-10: which nodes pi / full bringup / perception would start (evaluated in ROS 2 Humble)."""
    title = "Launch inventory (ROS 2 Humble): no NoIR node with default arguments; use_noir:=true still starts it"
    out = repo_root / "tools" / "onshape" / ".cache" / "ros_verify" / "candidate"
    try:
        recorded = (out / "stage_sha256.txt").read_text().strip()
        lines = [ln for ln in (out / "summary.txt").read_text().splitlines() if "launch-inventory" in ln]
    except OSError:
        return Check("ROS-10", "Hardware profile", title, NOT_TESTED, "no container result; run tools/onshape/scripts/ros_verify_candidate.sh")
    if recorded != stage_fingerprint(overlay_dir, candidate_text) or not lines:
        return Check("ROS-10", "Hardware profile", title, NOT_TESTED, "no launch inventory for this exact candidate/overlay")
    failed = [ln for ln in lines if not ln.startswith("PASS")]
    return Check("ROS-10", "Hardware profile", title, FAIL if failed else PASS,
                 "; ".join(ln.split(" ", 1)[1] for ln in lines) + ". billiebot_mission is not built in the billiebot-dev image "
                 "(pre-existing behaviortree_cpp export error), so 14_full_bringup's rung-13 include is reported unresolved; it "
                 "contains no NoIR node.")


def stage_fingerprint(overlay_dir: Path, candidate_text: str) -> str:
    """Same fingerprint as scripts/ros_verify_candidate.sh: candidate bytes + overlay files (C-sorted)."""
    import hashlib

    h = hashlib.sha256(candidate_text.encode("utf-8"))
    files = sorted((p for p in overlay_dir.rglob("*") if p.is_file() and not p.name.startswith(".")), key=lambda p: p.as_posix().encode())
    for p in files:
        h.update(p.read_bytes())
    return h.hexdigest()


def container_result(repo_root: Path, overlay_dir: Path, candidate_text: str) -> Check:
    title = "ROS 2 Humble: colcon install, Humble xacro, check_urdf, robot_state_publisher /tf_static"
    out = repo_root / "tools" / "onshape" / ".cache" / "ros_verify" / "candidate"
    how = "run tools/onshape/scripts/ros_verify_candidate.sh (billiebot-dev Docker image), then re-run validate"
    try:
        recorded = (out / "stage_sha256.txt").read_text().strip()
        summary = (out / "summary.txt").read_text().splitlines()
    except OSError:
        return Check("ROS-08", "ROS integration", title, NOT_TESTED, f"No container verification result found; {how}.")
    if recorded != stage_fingerprint(overlay_dir, candidate_text):
        return Check("ROS-08", "ROS integration", title, NOT_TESTED,
                     f"A container result exists but was produced for a different candidate/overlay; {how}.")
    failed = [ln for ln in summary if ln.startswith("FAIL")]
    passed = [ln for ln in summary if ln.startswith("PASS")]
    untested = [ln for ln in summary if ln.startswith("NOT TESTED")]
    detail = f"{len(passed)} container checks passed" + (f", {len(failed)} failed: {'; '.join(failed)}" if failed else "") \
        + (f"; {'; '.join(untested)}" if untested else "") + " (results: tools/onshape/.cache/ros_verify/candidate/)."
    return Check("ROS-08", "ROS integration", title, FAIL if failed else PASS, detail)


def sim_fingerprint(repo_root: Path, overlay_dir: Path, candidate_text: str) -> str:
    """Candidate + overlay + simulation harness (tools/onshape/sim), as written by sim/run_sim_tests.sh."""
    import hashlib

    h = hashlib.sha256(stage_fingerprint(overlay_dir, candidate_text).encode("ascii"))
    sim_dir = repo_root / "tools" / "onshape" / "sim"
    for p in sorted((q for q in sim_dir.rglob("*") if q.is_file() and "__pycache__" not in q.parts), key=lambda q: q.as_posix().encode()):
        h.update(p.read_bytes())
    return h.hexdigest()


def sim_results(repo_root: Path, overlay_dir: Path, candidate_text: str, results_dir: Path) -> list[Check]:
    """SIM-01..09 from the Gazebo harness (credited only for this exact candidate/overlay/harness)."""
    import json

    titles = {
        "SIM-01": "Gazebo model loading (valid mass, inertia, collision and joints)", "SIM-02": "Ground contact after settling",
        "SIM-03": "Static stability (no drift, bounce or tipping)", "SIM-04": "Straight-line motion", "SIM-05": "Differential-drive turning in place",
        "SIM-06": "Combined translation and rotation", "SIM-07": "Simulated sensor visibility / artificial self-occlusion",
        "SIM-08": "TF, joint states and odometry consistency", "SIM-09": "Loaded collision geometry inspection",
    }
    how = "run tools/onshape/sim/run_sim_tests.sh (billiebot-sim image: Gazebo Fortress), then re-run validate"
    try:
        recorded = (results_dir / "stage_sha256.txt").read_text().strip()
        data = json.loads((results_dir / "results.json").read_text())
    except (OSError, ValueError):
        return [Check(cid, "Gazebo simulation", title, NOT_TESTED, f"No Gazebo result found; {how}.") for cid, title in titles.items()]
    if recorded != sim_fingerprint(repo_root, overlay_dir, candidate_text):
        return [Check(cid, "Gazebo simulation", title, NOT_TESTED, f"Gazebo results exist for a different candidate/overlay/harness; {how}.")
                for cid, title in titles.items()]
    by_id = {r["id"]: r for r in data.get("checks", [])}
    out = []
    for cid, title in titles.items():
        r = by_id.get(cid)
        if r is None:
            out.append(Check(cid, "Gazebo simulation", title, NOT_TESTED, "not reported by the harness"))
        else:
            out.append(Check(cid, "Gazebo simulation", r.get("title", title), r["status"], r.get("detail", ""), r.get("data") or {}))
    return out
