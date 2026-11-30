"""CR-01: verification evidence must fail closed (ROS-08, ROS-10, NAV-09 and the apply gate)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from conftest import REPO

from billiebot_onshape.model_checks import D11_REQUIRED, controller_result
from billiebot_onshape.ros_check import (
    COMPLETE_MARKER,
    CONTAINER_REQUIRED,
    LAUNCH_INVENTORY_REQUIRED,
    TF_REQUIRED,
    container_result,
    launch_inventory_result,
    stage_fingerprint,
)

OVERLAY = REPO / "tools/onshape/ros_overlay"
CANDIDATE = "schema_version: 2\n# synthetic candidate text\n"
NAV = "controller_server: {}\n# synthetic nav2 params\n"


def write_container(repo: Path, lines=None, exit_status="0", complete=True, fingerprint=None) -> Path:
    out = repo / "tools/onshape/.cache/ros_verify/candidate"
    out.mkdir(parents=True, exist_ok=True)
    body = list(CONTAINER_REQUIRED) if lines is None else list(lines)
    (out / "summary.txt").write_text("\n".join(["xacro package: 2.1.1", *body] + ([COMPLETE_MARKER] if complete else [])) + "\n")
    if exit_status is not None:
        (out / "exit_status.txt").write_text(exit_status + "\n")
    (out / "stage_sha256.txt").write_text((fingerprint or stage_fingerprint(OVERLAY, CANDIDATE)) + "\n")
    return out


def write_d11(repo: Path, lines=None, exit_status="0", complete=True, nav=NAV) -> Path:
    out = repo / "tools/onshape/.cache/d11_verify"
    out.mkdir(parents=True, exist_ok=True)
    body = list(D11_REQUIRED) if lines is None else list(lines)
    (out / "summary.txt").write_text("\n".join(["dwb_critics 1.1.20", *body] + ([COMPLETE_MARKER] if complete else [])) + "\n")
    if exit_status is not None:
        (out / "exit_status.txt").write_text(exit_status + "\n")
    (out / "nav2_sha256.txt").write_text(hashlib.sha256(nav.encode()).hexdigest() + "\n")
    return out


def ros08(repo):
    return container_result(repo, OVERLAY, CANDIDATE)


# ---- ROS-08 ----------------------------------------------------------------------------------


def test_complete_successful_container_evidence_passes(tmp_path):
    write_container(tmp_path)
    assert ros08(tmp_path).status == "PASS"
    assert launch_inventory_result(tmp_path, OVERLAY, CANDIDATE).status == "PASS"


def test_mandatory_set_covers_frames_noir_absence_and_inventory():
    assert all(f"PASS /tf_static contains {f}" in CONTAINER_REQUIRED for f in TF_REQUIRED)
    assert "PASS /tf_static has no noir_link with default arguments" in CONTAINER_REQUIRED
    assert "PASS /tf_static has no noir_link_optical with default arguments" in CONTAINER_REQUIRED
    assert set(LAUNCH_INVENTORY_REQUIRED) <= set(CONTAINER_REQUIRED) and len(LAUNCH_INVENTORY_REQUIRED) == 6
    assert sum(line.startswith("PASS check_urdf") for line in CONTAINER_REQUIRED) == 5


@pytest.mark.parametrize("case", [
    "empty_summary", "missing_check", "missing_tf_frame_as_info", "noir_present", "explicit_fail", "not_tested",
    "malformed_line", "nonzero_exit", "missing_exit_status", "interrupted",
])
def test_incomplete_or_unsuccessful_container_evidence_never_passes(tmp_path, case):
    lines = list(CONTAINER_REQUIRED)
    kwargs = {}
    if case == "empty_summary":
        lines = []
    elif case == "missing_check":
        lines.remove("PASS check_urdf [use_sim:=true]")
    elif case == "missing_tf_frame_as_info":          # the old script reported this as INFO
        lines.remove("PASS /tf_static contains base_footprint")
        lines.append("INFO /tf_static lacks base_footprint")
    elif case == "noir_present":                       # old script: INFO; NoIR frames present by default
        lines.remove("PASS /tf_static has no noir_link with default arguments")
        lines.append("INFO /tf_static contains noir_link with default arguments")
    elif case == "explicit_fail":
        lines.append("FAIL robot_state_publisher reported errors (see rsp.log)")
    elif case == "not_tested":
        lines.remove("PASS check_urdf [defaults]")
        lines.append("NOT TESTED check_urdf (liburdfdom-tools not installed in image)")
    elif case == "malformed_line":
        lines.append("Traceback (most recent call last):")
    elif case == "nonzero_exit":
        kwargs["exit_status"] = "1"
    elif case == "missing_exit_status":
        kwargs["exit_status"] = None
    elif case == "interrupted":
        kwargs["complete"] = False
    write_container(tmp_path, lines, **kwargs)
    result = ros08(tmp_path)
    assert result.status == "FAIL", (case, result.detail)


def test_fingerprint_mismatch_is_not_credited(tmp_path):
    write_container(tmp_path, fingerprint="0" * 64)
    assert ros08(tmp_path).status == "NOT TESTED"
    assert launch_inventory_result(tmp_path, OVERLAY, CANDIDATE).status == "NOT TESTED"


def test_missing_evidence_is_not_tested(tmp_path):
    assert ros08(tmp_path).status == "NOT TESTED"


# ---- ROS-10 ----------------------------------------------------------------------------------


def test_partial_launch_inventory_fails(tmp_path):
    lines = [ln for ln in CONTAINER_REQUIRED if ln != "PASS launch-inventory perception.launch.py [defaults]"]
    write_container(tmp_path, lines)
    assert launch_inventory_result(tmp_path, OVERLAY, CANDIDATE).status == "FAIL"


# ---- NAV-09 ----------------------------------------------------------------------------------


def test_complete_d11_evidence_passes(tmp_path):
    write_d11(tmp_path)
    assert controller_result(tmp_path, NAV).status == "PASS"


@pytest.mark.parametrize("case", ["subset", "empty", "nonzero_exit", "missing_exit_status", "interrupted", "explicit_fail"])
def test_incomplete_d11_evidence_never_passes(tmp_path, case):
    lines, kwargs = list(D11_REQUIRED), {}
    if case == "subset":                               # some PASS lines, no FAIL: previously credited
        lines = lines[:2]
    elif case == "empty":
        lines = []
    elif case == "nonzero_exit":
        kwargs["exit_status"] = "1"
    elif case == "missing_exit_status":
        kwargs["exit_status"] = None
    elif case == "interrupted":
        kwargs["complete"] = False
    elif case == "explicit_fail":
        lines.append("FAIL BaseObstacle still loaded")
    write_d11(tmp_path, lines, **kwargs)
    assert controller_result(tmp_path, NAV).status == "FAIL", case


def test_d11_evidence_for_another_file_is_not_credited(tmp_path):
    write_d11(tmp_path, nav="something else\n")
    assert controller_result(tmp_path, NAV).status == "NOT TESTED"


# ---- scripts emit the evidence the gate requires -------------------------------------------------


def test_scripts_fail_closed():
    ros = (REPO / "tools/onshape/scripts/ros_verify_candidate.sh").read_text()
    assert "INFO /tf_static lacks" not in ros and "FAIL /tf_static lacks mandatory frame" in ros
    assert "FAIL /tf_static contains excluded-hardware frame" in ros and 'PASS /tf_static has no $f with default arguments' in ros
    assert ros.count('echo "COMPLETE"') == 1 and 'echo "$status" > "$OUT/exit_status.txt"' in ros
    # the fingerprint is taken from the staged files before the container runs
    assert ros.index("STAGE_FP=") < ros.index("docker run")
    d11 = (REPO / "tools/onshape/scripts/verify_d11_controller.sh").read_text()
    assert 'echo "COMPLETE"' in d11 and "exit $fail" in d11 and 'echo "$status" > "$OUT/exit_status.txt"' in d11
    for required in D11_REQUIRED:
        assert required in d11, required
    assert d11.count("fail=1") >= len(D11_REQUIRED)
