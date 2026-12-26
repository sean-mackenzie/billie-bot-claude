"""Tests of the offline diff-drive table (T09), which runs on the production arithmetic (INC-3).
Hand-checked reference values; source-drift tests tie the constants to the firmware and the registry."""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import diff_drive as dd  # noqa: E402

B, R, CPR = 0.310, 0.034, 2000.0
FW = dd.firmware_frame_rate_hz(30)


# --------------------------------------------------------------------- owner check values
def test_pure_rotation_1_rad_s_gives_0_155_m_s() -> None:
    assert dd.wheel_speeds(0.0, 1.0, B) == pytest.approx((-0.155, 0.155))
    assert dd.max_wheel_speed(0.0, 1.0, B) == pytest.approx(0.155)


def test_0_150_wheel_ceiling_gives_0_9677_rad_s() -> None:
    assert dd.max_pure_rotation_rate(B, 0.150) == pytest.approx(0.967742, abs=1e-6)
    v, w, s = dd.scale_to_limits(0.0, 1.0, B, wheel_max=0.15, v_max=0.15, w_max=1.0)
    assert (v, w) == pytest.approx((0.0, 0.967742), abs=1e-6) and s == pytest.approx(0.967742, abs=1e-6)


def test_0_3_m_s_plus_1_rad_s_gives_0_455_m_s() -> None:
    assert dd.max_wheel_speed(0.3, 1.0, B) == pytest.approx(0.455)
    assert dd.wheel_speeds(0.3, 1.0, B) == pytest.approx((0.145, 0.455))


def test_rev2_values_reproduced_with_superseded_b() -> None:
    assert dd.max_wheel_speed(0.0, 1.0, 0.298) == pytest.approx(0.149)
    assert dd.max_wheel_speed(0.3, 1.0, 0.298) == pytest.approx(0.449)
    assert dd.counts_per_loop_exact(0.449, R, CPR, FW) == pytest.approx(138.72, abs=0.01)  # Rev2: "139"


# ------------------------------------------------------------------- kinematic properties
@pytest.mark.parametrize("v, w", [(0.2, 0.0), (0.0, -0.7), (0.25, 0.8), (-0.1, 1.5)])
def test_forward_inverse_roundtrip(v, w) -> None:
    assert dd.body_twist(*dd.wheel_speeds(v, w, B), B) == pytest.approx((v, w))


@pytest.mark.parametrize("v, w", [(0.3, 1.0), (0.1, 2.0), (-0.4, -0.2), (0.12, 0.5)])
def test_scaling_preserves_curvature_and_respects_limits(v, w) -> None:
    vs, ws, s = dd.scale_to_limits(v, w, B, wheel_max=0.15, v_max=0.15, w_max=1.0)
    assert 0 < s <= 1
    assert dd.max_wheel_speed(vs, ws, B) <= 0.15 + 1e-12
    assert abs(vs) <= 0.15 + 1e-12 and abs(ws) <= 1.0 + 1e-12
    assert (vs, ws) == pytest.approx((v * s, w * s))


def test_command_inside_limits_is_unchanged() -> None:
    assert dd.scale_to_limits(0.05, 0.3, B, 0.15, 0.15, 1.0) == (0.05, 0.3, 1.0)


def test_invalid_limits_rejected() -> None:
    with pytest.raises(ValueError):
        dd.scale_to_limits(0.1, 0.1, 0.0, 0.15, 0.15, 1.0)


# -------------------------------------------------------------------- counts per loop
def test_firmware_frame_timing_33_ms() -> None:
    assert dd.firmware_frame_period_ms(30) == 33
    assert FW == pytest.approx(30.3030, abs=1e-4)


def test_one_cpl_is_3_24_mm_s() -> None:
    assert dd.mm_s_per_count_per_loop(R, CPR, FW) == pytest.approx(3.2368, abs=1e-4)


def test_host_rate_mismatch_sends_47_cpl_for_0_15_m_s() -> None:
    assert dd.counts_per_loop_exact(0.15, R, CPR, FW) == pytest.approx(46.34, abs=0.01)
    assert dd.host_counts_per_loop(0.15, R, CPR, 30.0) == 47
    assert dd.host_counts_per_loop(0.15, R, CPR, FW) == 46
    assert dd.realized_wheel_speed(47, R, CPR, FW) == pytest.approx(0.15213, abs=1e-5)


def test_host_rounding_is_signed_and_symmetric() -> None:
    assert dd.host_counts_per_loop(0.15, R, CPR, 30.0, sign=-1.0) == -47
    assert dd.host_counts_per_loop(-0.15, R, CPR, 30.0) == -47
    assert dd.host_counts_per_loop(0.0016, R, CPR, 30.0) == 0   # < 0.5 cpl: commanded motion is lost


def test_production_worst_wheel_vs_motor_capability() -> None:
    no_load = 126 / 60 * 2 * math.pi * R
    assert no_load == pytest.approx(0.4486, abs=1e-4)
    assert dd.max_wheel_speed(0.3, 1.0, B) > no_load          # exceeds by ~1.4 % at b = 0.310
    assert dd.host_counts_per_loop(0.455, R, CPR, 30.0) == 142  # still <= MAX_CPL 150
    assert dd.realized_wheel_speed(150, R, CPR, FW) == pytest.approx(0.4855, abs=1e-4)


# --------------------------------------------------- drift guards against the real sources
def test_the_table_uses_the_production_implementation() -> None:
    """One runtime implementation: the names are the production objects, not copies."""
    from billiebot_base import diff_drive as production
    assert Path(production.__file__) == REPO / "billiebot_ws/src/billiebot_base/billiebot_base/diff_drive.py"
    for name in ("wheel_speeds", "body_twist", "max_wheel_speed", "scale_to_limits", "max_pure_rotation_rate",
                 "firmware_frame_period_ms"):
        assert getattr(dd, name) is getattr(production, name)


@pytest.mark.parametrize("v", [0.05, 0.15, 0.2, 0.25, 0.449, 0.455])
def test_historical_host_conversion_ran_one_percent_fast(v) -> None:
    """base_bridge divided by 30.0 Hz where the firmware frame is 1/0.033 s: 33/33.33 of the right period.
    Written out here independently of both functions."""
    historical = v / (2 * math.pi * R) * CPR / 30.0
    assert dd.host_counts_per_loop(v, R, CPR, 30.0) == round(historical)
    assert historical / dd.counts_per_loop_exact(v, R, CPR, FW) == pytest.approx(1.0 / (30 * 0.033))


def test_firmware_timing_matches_revb_source() -> None:
    ino = (REPO / "firmware/motor_nano/RevB/ROSArduinoBridge/ROSArduinoBridge.ino").read_text()
    rate = int(re.search(r"#define\s+PID_RATE\s+(\d+)", ino).group(1))
    assert "const int PID_INTERVAL = 1000 / PID_RATE;" in ino and "nextPID += PID_INTERVAL;" in ino
    assert dd.firmware_frame_period_ms(rate) == 33


def test_parameters_match_their_owners() -> None:
    """r and b: the protected copies in base_driver.yaml; N: its one nominal owner, the registry."""
    import yaml
    src = REPO / "billiebot_ws/src"
    p = yaml.safe_load((src / "billiebot_base/config/base_driver.yaml").read_text())["base_bridge"]["ros__parameters"]
    assert (p["wheel_separation"], p["wheel_radius"]) == (B, R)
    assert "encoder_ticks_per_rev" not in p and "pid_rate_hz" not in p
    registry = yaml.safe_load((src / "billiebot_common/config/parameter_registry.yaml").read_text())
    n = registry["parameters"]["drive.encoder_counts_per_wheel_rev"]["nominal"]
    assert n["owner"] == "registry" and n["value"] == CPR


def test_report_renders() -> None:
    out = dd.report([dd.Geometry("a", 0.298), dd.Geometry("b", 0.310)])
    assert "0.4550 m/s" in out and "46.34 / 47" in out
