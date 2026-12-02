"""Mutation tests for tools/validation/cad_baseline_guard.py (EBR corrective action T06).

Every test mutates a *scratch clone* of this repository; the real working tree is never modified.
The clone needs the anchor tag. In CI, check out with full history and tags; when the tag is
unavailable these tests FAIL rather than skip.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
SRC_REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import cad_baseline_guard as guard  # noqa: E402

POLICY = "tools/validation/cad_baseline_policy.yaml"
GEOM = "billiebot_ws/src/billiebot_description/config/geometry.yaml"
BASE = "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
NAV = "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"
URDF = "billiebot_ws/src/billiebot_description/urdf/billiebot.urdf.xacro"
IMU = "billiebot_ws/src/billiebot_description/urdf/imu.xacro"
DESC_LAUNCH = "billiebot_ws/src/billiebot_description/launch/description.launch.py"
PI_LAUNCH = "billiebot_ws/src/billiebot_bringup/launch/pi.launch.py"
RECORD = "hardware/geometry/approved/approval_record.yaml"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture(scope="session")
def seed_clone(tmp_path_factory) -> Path:
    """One local clone with the anchor tag; the guard's own files are copied from the source tree,
    so the tests also run before they are committed."""
    dest = tmp_path_factory.mktemp("seed") / "repo"
    subprocess.run(["git", "clone", "-q", "--no-checkout", str(SRC_REPO), str(dest)], check=True)
    anchor = yaml.safe_load((SRC_REPO / POLICY).read_text())["anchor"]
    try:
        _git(dest, "fetch", "-q", str(SRC_REPO), f"refs/tags/{anchor['tag']}:refs/tags/{anchor['tag']}")
    except subprocess.CalledProcessError:
        pytest.fail(f"anchor tag {anchor['tag']} unavailable in {SRC_REPO} (CI must fetch tags and full history)")
    _git(dest, "checkout", "-q", anchor["commit"])
    for rel in (POLICY, "tools/validation/cad_baseline_guard.py"):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC_REPO / rel, dest / rel)
    return dest


@pytest.fixture
def repo(seed_clone: Path, tmp_path: Path) -> Path:
    dest = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(seed_clone), str(dest)], check=True)
    tag = yaml.safe_load((seed_clone / POLICY).read_text())["anchor"]["tag"]
    _git(dest, "fetch", "-q", str(seed_clone), f"refs/tags/{tag}:refs/tags/{tag}")
    _git(dest, "checkout", "-q", _git(seed_clone, "rev-parse", "HEAD"))
    for rel in (POLICY, "tools/validation/cad_baseline_guard.py"):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(seed_clone / rel, dest / rel)
    return dest


def run(repo: Path, mode: str, base_ref: str | None = None) -> guard.Report:
    rep, _ = guard.run(repo, repo / POLICY, mode, base_ref)
    return rep


def failed_checks(rep: guard.Report) -> set[str]:
    return {c for s, c, _ in rep.results if s == "FAIL"}


def fail_text(rep: guard.Report) -> str:
    return "\n".join(m for s, _, m in rep.results if s == "FAIL")


def edit(repo: Path, rel: str, old: str, new: str, count: int = 1) -> None:
    p = repo / rel
    text = p.read_text(encoding="utf-8")
    assert text.count(old) >= 1, f"mutation anchor {old!r} not found in {rel}"
    p.write_text(text.replace(old, new, count), encoding="utf-8")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------------------- baseline
@pytest.mark.parametrize("mode", guard.MODES)
def test_unmodified_baseline_passes(repo: Path, mode: str) -> None:
    rep = run(repo, mode)
    assert not rep.failed, fail_text(rep)
    assert {"ANC-01", "ANC-04", "ANC-06", "T1-HASH", "T2-BASE", "T2-NAV", "T2-LAUNCH", "T2-URDF"} <= {c for s, c, _ in rep.results if s == "PASS"}


def test_policy_inventory_is_the_approved_18(repo: Path) -> None:
    pol = yaml.safe_load((repo / POLICY).read_text())
    record = yaml.safe_load((repo / RECORD).read_text())
    assert len(pol["tier1"]) == 10 and len(pol["tier2"]) == 8
    assert set(pol["tier1"]) | set(pol["tier2"]) == {f["path"] for f in record["files"]}


# ----------------------------------------------------------------------- geometry mutations
def test_changed_sensor_position_tier2(repo: Path) -> None:
    edit(repo, URDF, "${f_laser['xyz'][0]} ${f_laser['xyz'][1]}", "${f_laser['xyz'][0] + 0.005} ${f_laser['xyz'][1]}")
    rep = run(repo, "phase-minus-1")
    assert "T2-URDF" in failed_checks(rep) and "laser_joint" in fail_text(rep)


def test_changed_sensor_position_in_geometry_yaml_tier1(repo: Path) -> None:
    edit(repo, GEOM, "xyz: [0.134, 0.0, 0.218]", "xyz: [0.134, 0.0, 0.228]")
    rep = run(repo, "phase-minus-1")
    assert {"T1-HASH", "T2-URDF"} <= failed_checks(rep)


def test_changed_sensor_orientation(repo: Path) -> None:
    edit(repo, URDF, "rpy=\"${f_oakd['rpy'][0]} ${f_oakd['rpy'][1]}", "rpy=\"${f_oakd['rpy'][0]} ${f_oakd['rpy'][1] + 0.01}")
    rep = run(repo, "phase-minus-1")
    assert "T2-URDF" in failed_checks(rep) and "oakd_joint" in fail_text(rep)


def test_changed_imu_orientation(repo: Path) -> None:
    edit(repo, URDF, "${f_imu['rpy'][2]}", "${f_imu['rpy'][2] + 3.141592653589793}")
    rep = run(repo, "phase-minus-1")
    assert "T2-URDF" in failed_checks(rep) and "[all_sensors_and_imu]" in fail_text(rep) and "imu_joint" in fail_text(rep)


def test_changed_wheel_separation(repo: Path) -> None:
    edit(repo, BASE, "wheel_separation: 0.31", "wheel_separation: 0.298")
    rep = run(repo, "phase-minus-1")
    assert "T2-BASE" in failed_checks(rep) and "wheel_separation" in fail_text(rep)


def test_changed_wheel_radius(repo: Path) -> None:
    edit(repo, BASE, "wheel_radius: 0.034", "wheel_radius: 0.0345")
    rep = run(repo, "phase-minus-1")
    assert "T2-BASE" in failed_checks(rep) and "wheel_radius" in fail_text(rep)


def test_changed_nominal_wheel_separation_in_geometry_yaml(repo: Path) -> None:
    edit(repo, GEOM, "wheel_separation: {value: 0.31,", "wheel_separation: {value: 0.298,")
    rep = run(repo, "phase-minus-1")
    assert "T1-HASH" in failed_checks(rep)


def test_changed_collision_geometry(repo: Path) -> None:
    edit(repo, GEOM, "size: [0.32, 0.27, 0.004]", "size: [0.30, 0.27, 0.004]")
    rep = run(repo, "phase-minus-1")
    assert {"T1-HASH", "T2-URDF"} <= failed_checks(rep) and "collision" in fail_text(rep)


def test_tier2_redirect_to_other_geometry_file(repo: Path) -> None:
    """A Tier-2-only edit that points the xacro default at a different geometry file is caught."""
    src = repo / GEOM
    alt = src.with_name("geometry_alt.yaml")
    alt.write_text(src.read_text().replace("radius: 0.012", "radius: 0.015"))
    edit(repo, URDF, "/config/geometry.yaml\"/>", "/config/geometry_alt.yaml\"/>")
    rep = run(repo, "phase-minus-1")
    assert "T2-URDF" in failed_checks(rep) and "T1-HASH" not in failed_checks(rep)


def test_changed_nav2_footprint(repo: Path) -> None:
    edit(repo, NAV, "[0.2800, -0.1350]", "[0.2900, -0.1350]")  # first occurrence: local_costmap
    rep = run(repo, "phase-minus-1")
    assert "T2-NAV" in failed_checks(rep) and "local_costmap.footprint" in fail_text(rep)


def test_reintroduced_robot_radius_and_removed_footprint_critic(repo: Path) -> None:
    edit(repo, NAV, "      footprint_padding: 0.01\n", "      footprint_padding: 0.01\n      robot_radius: 0.18\n")
    edit(repo, NAV, '"ObstacleFootprint", "GoalAlign"', '"BaseObstacle", "GoalAlign"')
    rep = run(repo, "phase-minus-1")
    assert "robot_radius.present" in fail_text(rep) and "critics" in fail_text(rep)


# ------------------------------------------------------------------- missing protected fields
def test_missing_protected_field_base_driver(repo: Path) -> None:
    edit(repo, BASE, "    wheel_separation: 0.31\n", "")
    rep = run(repo, "phase-minus-1")
    assert "T2-BASE" in failed_checks(rep) and "missing" in fail_text(rep)


def test_missing_protected_field_nav2(repo: Path) -> None:
    p = repo / NAV
    text = p.read_text()
    idx = text.index("global_costmap:")
    p.write_text(text[:idx] + text[idx:].replace("      footprint_padding: 0.01\n", "", 1))
    rep = run(repo, "phase-minus-1")
    assert "T2-NAV" in failed_checks(rep) and "global_costmap.footprint_padding" in fail_text(rep)


def test_missing_protected_launch_fact(repo: Path) -> None:
    text = (repo / PI_LAUNCH).read_text()
    (repo / PI_LAUNCH).write_text(re.sub(r"\n\s*DeclareLaunchArgument\('use_noir'[^\n]*\n", "\n", text))
    rep = run(repo, "phase-minus-1")
    assert "T2-LAUNCH" in failed_checks(rep) and "declare use_noir" in fail_text(rep)


def test_changed_launch_default_alters_description(repo: Path) -> None:
    edit(repo, DESC_LAUNCH, "DeclareLaunchArgument('use_noir', default_value='false')",
         "DeclareLaunchArgument('use_noir', default_value='true')")
    rep = run(repo, "phase-minus-1")
    assert {"T2-LAUNCH", "T2-URDF"} <= failed_checks(rep) and "noir_link" in fail_text(rep)


def test_unparseable_tier2_file_fails_clearly(repo: Path) -> None:
    (repo / NAV).write_text("local_costmap: [unbalanced\n")
    rep = run(repo, "phase-minus-1")
    assert "T2-NAV" in failed_checks(rep)


# ---------------------------------------------------------------------------- frame identity
def test_altered_frame_name_in_urdf(repo: Path) -> None:
    edit(repo, IMU, '<link name="imu_link">', '<link name="imu_frame">')
    edit(repo, IMU, '<child link="imu_link"/>', '<child link="imu_frame"/>')
    rep = run(repo, "phase-minus-1")
    assert "T2-URDF" in failed_checks(rep) and "imu_link" in fail_text(rep)


def test_altered_frame_id_in_base_driver_and_nav2(repo: Path) -> None:
    edit(repo, BASE, "base_frame: base_link", "base_frame: base_footprint")
    edit(repo, NAV, "      robot_base_frame: base_link\n      # robot_radius", "      robot_base_frame: chassis\n      # robot_radius")
    rep = run(repo, "phase-minus-1")
    assert {"T2-BASE", "T2-NAV"} <= failed_checks(rep)


# --------------------------------------------------------------------- approval reference
def test_altered_working_tree_approval_record(repo: Path) -> None:
    edit(repo, RECORD, "applied_at_utc: 20261130T230210Z", "applied_at_utc: 20261201T000000Z")
    rep = run(repo, "ebr-strict")
    assert "ANC-06" in failed_checks(rep)


def test_policy_anchor_pin_changed(repo: Path) -> None:
    edit(repo, POLICY, "commit: 96348de285a8f4d65502acbede5bbe376d88e2a6", "commit: 022f7cb0000000000000000000000000000000000"[:48])
    rep = run(repo, "ebr-strict")
    assert rep.failed and ({"ANC-02", "ANC-00"} & failed_checks(rep))


def test_anchor_tag_moved(repo: Path) -> None:
    tag = yaml.safe_load((repo / POLICY).read_text())["anchor"]["tag"]
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "tag", "-f", "-a", tag, "-m", "moved", "HEAD~1")
    rep = run(repo, "ebr-strict")
    assert {"ANC-01", "ANC-02"} <= failed_checks(rep)


def test_protected_inventory_reduced_in_policy(repo: Path) -> None:
    edit(repo, POLICY, "  - billiebot_ws/src/billiebot_base/config/base_driver.yaml\n", "")
    rep = run(repo, "ebr-strict")
    assert "ANC-04" in failed_checks(rep)


def test_policy_change_detected_against_base_ref(repo: Path) -> None:
    _git(repo, "add", POLICY, "tools/validation/cad_baseline_guard.py")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base with policy")
    edit(repo, POLICY, "enforced_mode: ebr-strict", "enforced_mode: phase-minus-1")
    rep, mode = guard.run(repo, repo / POLICY, None, "HEAD")
    assert mode == "phase-minus-1" and "GOV-01" in failed_checks(rep)


def test_simultaneous_change_of_geometry_and_local_expected_values(repo: Path) -> None:
    """Change the nominal wheel separation and every local expected value consistently:
    geometry.yaml, base_driver.yaml, and the result hashes in approval_record.yaml. The existing
    working-tree sync-check would see a self-consistent state. The anchor-based guard must not."""
    edit(repo, GEOM, "wheel_separation: {value: 0.31,", "wheel_separation: {value: 0.298,")
    edit(repo, BASE, "wheel_separation: 0.31", "wheel_separation: 0.298")
    rec = repo / RECORD
    text = rec.read_text()
    for rel in (GEOM, BASE):
        old = next(f["result_sha256"] for f in yaml.safe_load(text)["files"] if f["path"] == rel)
        text = text.replace(old, sha(repo / rel))
    rec.write_text(text)
    for mode in guard.MODES:
        rep = run(repo, mode)
        assert {"ANC-06", "T1-HASH", "T2-BASE"} <= failed_checks(rep), (mode, fail_text(rep))


# ----------------------------------------------------- legitimate non-geometric Tier 2 change
def test_non_geometric_change_passes_phase_minus_1_but_fails_ebr_strict(repo: Path) -> None:
    edit(repo, BASE, "cmd_timeout_sec: 0.5", "cmd_timeout_sec: 0.4  # example software change")
    edit(repo, BASE, "battery_divider_ratio: 6.0", "battery_divider_ratio: 5.7012")
    edit(repo, NAV, "inflation_radius: 0.55", "inflation_radius: 0.50")
    edit(repo, DESC_LAUNCH, "        Node(\n", "        DeclareLaunchArgument('log_level', default_value='info'),\n\n        Node(\n")
    edit(repo, PI_LAUNCH, "_include('12_cognition.launch.py'),", "_include('12_cognition.launch.py'),  # software-only edit")
    edit(repo, IMU, "<joint name=\"imu_joint\" type=\"fixed\">", "<!-- comment-only edit -->\n        <joint name=\"imu_joint\" type=\"fixed\">")
    phase = run(repo, "phase-minus-1")
    assert not phase.failed, fail_text(phase)
    strict = run(repo, "ebr-strict")
    assert failed_checks(strict) == {"T2-HASH"}, fail_text(strict)
