"""E1 tests that need the built ROS workspace: overlay ordering with rclpy, launch-time resolution
(success and failure), the installed entry points, and compatibility of the original
tools/calibration command and tests. Run by `colcon test` after the workspace is built and sourced;
they fail (never skip) when that environment is missing."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from billiebot_common.config.resolver import ResolverInputs, resolve_and_write

from conftest import NOW, acc_rec, accepted_file

PKG = Path(__file__).resolve().parents[1]


def _prefix() -> Path:
    from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    try:
        return Path(get_package_prefix("billiebot_common"))
    except PackageNotFoundError:
        pytest.fail("billiebot_common is not installed in the sourced workspace (build and source install/setup.bash)")


# ------------------------------------------------------------------ 21 overlay ordering
def test_overlay_is_applied_after_the_nominal_file(full_root, tmp_path):
    import rclpy
    from rclpy.node import Node

    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    _, eff = resolve_and_write(ResolverInputs(full_root, accepted=acc, now=NOW), tmp_path / "rt")
    nominal = tmp_path / "nominal.yaml"
    nominal.write_text("config_probe:\n  ros__parameters:\n    wheel_separation: 0.298\n"
                       "    configuration_identity: unresolved\n")
    from billiebot_common.config.launch_support import parameter_files
    files = parameter_files(eff, "config_probe", [nominal])
    assert files[0] == str(nominal) and files[-1].endswith("ros/config_probe.yaml")
    args = ["--ros-args"] + [x for f in files for x in ("--params-file", f)]
    ctx = rclpy.Context()
    rclpy.init(args=args, context=ctx)
    try:
        node = Node("config_probe", context=ctx, automatically_declare_parameters_from_overrides=True)
        ident = json.loads((eff / "identity.json").read_text())
        assert node.get_parameter("wheel_separation").value == 0.321
        assert node.get_parameter("configuration_identity").value == ident["configuration_sha256"]
        node.destroy_node()
    finally:
        rclpy.shutdown(context=ctx)


# ------------------------------------------------------------------ 22 launch-time resolution
def _launch(tmp_path: Path, config_root: Path, out: Path, report: Path) -> int:
    from launch import LaunchDescription, LaunchService
    from launch.actions import IncludeLaunchDescription
    from launch.launch_description_sources import PythonLaunchDescriptionSource

    share = _prefix() / "share" / "billiebot_common" / "launch" / "config_demo.launch.py"
    assert share.is_file(), share
    ld = LaunchDescription([IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(share)),
        launch_arguments={"config_root": str(config_root), "output_dir": str(out), "report_file": str(report)}.items())])
    ls = LaunchService(argv=[])
    ls.include_launch_description(ld)
    return ls.run()


def test_launch_resolves_before_the_node_starts(full_root, tmp_path):
    out, report = tmp_path / "rt", tmp_path / "report.json"
    assert _launch(tmp_path, full_root, out, report) == 0
    got = json.loads(report.read_text())
    ident = json.loads((out / "effective" / "identity.json").read_text())
    assert got["configuration_identity"] == ident["configuration_sha256"]
    assert got["wheel_separation"] == 0.31 and got["wheel_radius"] == 0.034


def test_failed_resolution_starts_no_node(full_root, tmp_path):
    out, report = tmp_path / "rt", tmp_path / "report.json"
    (out / "effective").mkdir(parents=True)
    (out / "effective" / "identity.json").write_text("{\"stale\": true}")
    (full_root / "hardware/calibration").mkdir(parents=True)
    accepted_file(full_root / "hardware/calibration", {"drive.wheel_separation": acc_rec(float("nan"))}).rename(
        full_root / "hardware/calibration/accepted_calibration.yaml")
    assert _launch(tmp_path, full_root, out, report) != 0
    assert not report.exists(), "the probe node must not have started"
    assert not (out / "effective").exists(), "stale outputs are removed on failure"


# ------------------------------------------------------------------ 24 installed entry points
def test_installed_entry_points(full_root, tmp_path):
    lib = _prefix() / "lib" / "billiebot_common"
    for exe in ("resolve_config", "config_probe"):
        assert (lib / exe).is_file(), exe
    ok = subprocess.run([str(lib / "resolve_config"), "--config-root", str(full_root), "--output-dir", str(tmp_path / "rt")],
                        capture_output=True, text=True, timeout=120)
    assert ok.returncode == 0, ok.stderr
    assert "configuration_sha256" in ok.stdout and "INHIBITED" in ok.stdout
    bad = subprocess.run([str(lib / "resolve_config"), "--config-root", str(full_root), "--output-dir", str(tmp_path / "rt"),
                          "--override", str(full_root / "nonexistent.calibration-override.yaml")],
                         capture_output=True, text=True, timeout=120)
    assert bad.returncode == 2 and "FLT-CFG" in bad.stderr
    assert not (tmp_path / "rt" / "effective").exists()
    missing = subprocess.run([str(lib / "resolve_config"), "--output-dir", str(tmp_path / "rt")], capture_output=True, text=True,
                             timeout=120, env={k: v for k, v in os.environ.items() if k != "BILLIEBOT_CONFIG_ROOT"})
    assert missing.returncode == 2 and "configuration root not given" in missing.stderr


# ------------------------------------------------------------------ 25 compatibility
def test_original_command_still_works(repo_root):
    cmd = repo_root / "tools" / "calibration" / "calibration_layers.py"
    for args, expect in ((["check-ownership"], "check-ownership: OK (0 errors, 0 warnings)"),
                         (["resolve", "--override", ""], "drive.wheel_separation")):
        r = subprocess.run([sys.executable, str(cmd), *args], capture_output=True, text=True, timeout=120, cwd=repo_root)
        assert r.returncode == 0, r.stdout + r.stderr
        assert expect in r.stdout


def test_original_calibration_tests_pass(repo_root):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:anyio", "-p", "no:cacheprovider",
                        str(repo_root / "tools" / "calibration" / "tests")], capture_output=True, text=True, timeout=300,
                       cwd=repo_root)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]
    assert "27 passed" in r.stdout
