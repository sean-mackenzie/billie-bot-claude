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

from conftest import FIRMWARE_RUNNING, NOW, acc_rec, accepted_file, dump, pqr_doc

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
def _launch(tmp_path: Path, config_root: Path, out: Path, report: Path, **extra: str) -> int:
    from launch import LaunchDescription, LaunchService
    from launch.actions import IncludeLaunchDescription
    from launch.launch_description_sources import PythonLaunchDescriptionSource

    share = _prefix() / "share" / "billiebot_common" / "launch" / "config_demo.launch.py"
    assert share.is_file(), share
    ld = LaunchDescription([IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(share)),
        launch_arguments={"config_root": str(config_root), "output_dir": str(out), "report_file": str(report),
                          **extra}.items())])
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
    resolve_and_write(ResolverInputs(full_root, now=NOW), out)  # earlier, now stale, generated outputs
    assert (out / "effective" / "identity.json").exists()
    (full_root / "hardware/calibration").mkdir(parents=True)
    accepted_file(full_root / "hardware/calibration", {"drive.wheel_separation": acc_rec(float("nan"))}).rename(
        full_root / "hardware/calibration/accepted_calibration.yaml")
    assert _launch(tmp_path, full_root, out, report) != 0
    assert not report.exists(), "the probe node must not have started"
    assert not (out / "effective").exists(), "stale outputs are removed on failure"


def test_invalid_firmware_identity_starts_no_node(full_root, tmp_path):
    """A failure in input selection, before the resolver runs, still blocks the node and clears outputs."""
    out, report = tmp_path / "rt", tmp_path / "report.json"
    assert _launch(tmp_path, full_root, out, report) == 0 and report.exists()
    report.unlink()
    bad = dump(tmp_path / "fw.yaml", {"motor_nano": {"source_commit": "not-hex", "build": "b"}, "sensor_nano": None})
    assert _launch(tmp_path, full_root, out, report, firmware_identity=str(bad)) != 0
    assert not report.exists(), "the probe node must not have started"
    assert not (out / "effective").exists(), "stale outputs are removed on an input failure"


def test_unsafe_output_directory_starts_no_node_and_deletes_nothing(full_root, tmp_path):
    """INC1B-F02: an unmarked `effective` directory, or a selected input inside the generated one,
    fails the launch before the node starts; nothing is deleted, and no stale directory is used."""
    out, report = tmp_path / "rt", tmp_path / "report.json"
    (out / "effective").mkdir(parents=True)
    (out / "effective" / "notes.txt").write_text("owner notes")
    assert _launch(tmp_path, full_root, out, report) != 0
    assert not report.exists() and (out / "effective" / "notes.txt").read_text() == "owner notes"
    out2 = tmp_path / "rt2"
    assert _launch(tmp_path, full_root, out2, report) == 0 and report.exists()
    report.unlink()
    fw = dump(out2 / "effective" / "fw.yaml", FIRMWARE_RUNNING)
    assert _launch(tmp_path, full_root, out2, report, firmware_identity=str(fw)) != 0
    assert not report.exists(), "the probe node must not have started"
    assert fw.exists(), "the firmware identity input is preserved"


def test_launch_and_cli_resolve_equivalent_inputs_identically(full_root, tmp_path):
    record = dump(tmp_path / "pqr.yaml", pqr_doc())
    fw = dump(tmp_path / "fw.yaml", FIRMWARE_RUNNING)
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321, measured_utc="2026-01-05T10:00:00Z",
                                                                     accepted_utc="2026-01-06T10:00:00Z")})
    args = {"host_role": "jetson", "accepted": str(acc), "pqr": str(record), "firmware_identity": str(fw)}
    out, report = tmp_path / "launch", tmp_path / "report.json"
    assert _launch(tmp_path, full_root, out, report, **args) == 0
    exe = _prefix() / "lib" / "billiebot_common" / "resolve_config"
    cli = subprocess.run([str(exe), "--config-root", str(full_root), "--output-dir", str(tmp_path / "cli")]
                         + [x for k, v in args.items() for x in (f"--{k.replace('_', '-')}", v)],
                         capture_output=True, text=True, timeout=120)
    assert cli.returncode == 0, cli.stderr
    a, b = out / "effective", tmp_path / "cli" / "effective"
    for name in ("identity.json", "effective_config.yaml", "ros/config_probe.yaml"):
        assert a.joinpath(name).read_bytes() == b.joinpath(name).read_bytes(), name
    assert json.loads(report.read_text())["configuration_identity"] == json.loads(a.joinpath("identity.json").read_text())[
        "configuration_sha256"]


def test_launch_applies_environment_defaults_and_explicit_precedence(full_root, tmp_path, monkeypatch):
    monkeypatch.setenv("BILLIEBOT_HOST_ROLE", "jetson")
    for name, extra in (("env", {}), ("arg", {"host_role": "pi"})):
        out = tmp_path / name
        assert _launch(tmp_path, full_root, out, tmp_path / f"{name}.json", **extra) == 0
        role = json.loads((out / "effective" / "identity.json").read_text())["host"]["host_role"]
        assert role == ("jetson" if name == "env" else "pi")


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
    ok = subprocess.run([str(lib / "resolve_config"), "--config-root", str(full_root), "--output-dir", str(tmp_path / "rt")],
                        capture_output=True, text=True, timeout=120)
    assert ok.returncode == 0 and (tmp_path / "rt" / "effective").exists()
    badfw = subprocess.run([str(lib / "resolve_config"), "--config-root", str(full_root), "--output-dir",
                            str(tmp_path / "rt"), "--firmware-identity", str(tmp_path / "missing.yaml")],
                           capture_output=True, text=True, timeout=120)
    assert badfw.returncode == 2 and "firmware identity" in badfw.stderr
    assert not (tmp_path / "rt" / "effective").exists()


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
