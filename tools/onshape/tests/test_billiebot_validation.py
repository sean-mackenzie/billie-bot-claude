"""BillieBot-specific validation: identity base, wheels, ground plane, cameras, LiDAR, tree."""

from __future__ import annotations

import math

import numpy as np
import synthetic
from synthetic import cs

from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.validation import FAIL, NOT_TESTED, PASS, run_validation


def checks_for(cfg, mutate=None, raw_mutate=None):
    raw = synthetic.raw_data(mutate)
    if raw_mutate:
        raw_mutate(raw)
    ex = compute_extraction(raw, cfg)
    return ex, {c.id: c for c in run_validation(ex)}


def _feat(asm, name):
    return next(f for f in asm["rootAssembly"]["features"] if f["featureData"].get("name") == name)


def test_baseline_synthetic_checks(cfg):
    ex, c = checks_for(cfg)
    for cid in ("CS-01", "CS-02", "CS-03", "WHL-03", "WHL-04", "WHL-05", "WHL-06", "WHL-11", "GND-left", "GND-right", "GND-caster",
                "SEN-OPT-oakd_link", "SEN-OPT-thermal_link", "SEN-LIDAR-01", "FRM-07", "NAV-01", "SEN-OAKD-01", "SEN-MIC-01"):
        assert c[cid].status == PASS, (cid, c[cid].detail)
    assert c["FRM-01"].status == PASS  # NoIR is excluded hardware (D-2): absence is not a failure
    assert "SEN-OPT-noir_link" not in c     # reported once as NOT APPLICABLE by HW-02 instead
    assert c["API-01"].status == NOT_TESTED  # synthetic data never exercised live access
    assert all(v.status == NOT_TESTED for k, v in c.items() if k.startswith("CAL-") and k != "CAL-NOIR-01")
    assert c["CAL-NOIR-01"].status == "NOT APPLICABLE"
    assert not [k for k, v in c.items() if v.status == FAIL]


def test_base_link_identity_detects_offset(cfg):
    def mutate(asm):
        _feat(asm, "frame_base_link")["featureData"]["mateConnectorCS"] = cs((1.0, 0, 0), (1, 0, 0), (0, 0, 1))
        return asm

    ex, c = checks_for(cfg, mutate)
    assert c["CS-01"].status == FAIL and "assembly origin" in c["CS-01"].detail
    # The general formula still expresses every frame relative to the (offset) base_link.
    assert np.allclose(ex.frames["laser_frame"].pose_base.xyz_mm, [133.0, 0.0, 218.0])


def test_wheel_asymmetry_detected(cfg):
    def mutate(asm):
        occ = next(o for o in asm["rootAssembly"]["occurrences"] if o["path"] == ["Ihub2"])
        occ["transform"][7] -= 0.002  # right hub 2 mm further out
        return asm

    _, c = checks_for(cfg, mutate)
    assert c["WHL-05"].status == FAIL


def test_reversed_wheel_axis_detected(cfg):
    def mutate(asm):
        _feat(asm, "frame_left_wheel")["featureData"]["mateConnectorCS"] = cs((0, 0, -6), (1, 0, 0), (0, 0, 1))
        return asm

    _, c = checks_for(cfg, mutate)
    assert c["WHL-02-frame_left_wheel"].status == FAIL
    assert c["WHL-03"].status == FAIL


def test_wheel_separation_derivation(cfg):
    ex, _ = checks_for(cfg)
    assert ex.mobility.wheel_separation_m == pytest_approx(0.310)
    assert ex.mobility.wheel_radius_m == pytest_approx(0.034)
    assert ex.mobility.left.width_m == pytest_approx(0.026)


def pytest_approx(v, tol=1e-12):
    import pytest

    return pytest.approx(v, abs=tol)


def test_ground_plane_inconsistency_detected(cfg):
    def mutate(asm):
        _feat(asm, "frame_base_footprint")["featureData"]["mateConnectorCS"] = cs((0, 0, -36), (1, 0, 0), (0, 0, 1))
        return asm

    _, c = checks_for(cfg, mutate)
    assert c["GND-left"].status == FAIL and c["GND-caster"].status == FAIL


def test_double_applied_optical_rotation_detected(cfg):
    from billiebot_onshape.transforms import standard_optical_rotation

    R2 = standard_optical_rotation() @ standard_optical_rotation()

    def mutate(asm):
        # optical connector defined in the part frame so that body->optical = R_opt @ R_opt
        oakd = next(o for o in asm["rootAssembly"]["occurrences"] if o["path"] == ["Ioakd"])
        R_occ = np.asarray(oakd["transform"], float).reshape(4, 4)[:3, :3]
        body = _feat(asm, "frame_oakd_link")["featureData"]["mateConnectorCS"]
        R_body_local = np.column_stack([body["xAxis"], body["yAxis"], body["zAxis"]])
        R_opt_local = R_body_local @ R2
        _feat(asm, "frame_oakd_link_optical")["featureData"]["mateConnectorCS"] = {
            "origin": body["origin"], "xAxis": R_opt_local[:, 0].tolist(), "yAxis": R_opt_local[:, 1].tolist(), "zAxis": R_opt_local[:, 2].tolist()}
        return asm

    _, c = checks_for(cfg, mutate)
    assert c["SEN-OPT-oakd_link"].status == FAIL


def test_tilted_lidar_detected(cfg):
    def mutate(asm):
        _feat(asm, "frame_laser_frame")["featureData"]["mateConnectorCS"] = cs(
            (0, 0, 21), (0, math.cos(0.05), math.sin(0.05)), (0, -math.sin(0.05), math.cos(0.05)))
        return asm

    _, c = checks_for(cfg, mutate)
    assert c["SEN-LIDAR-01"].status == FAIL


def test_parent_child_relationships(cfg):
    ex, _ = checks_for(cfg)
    assert ex.frames["oakd_link_optical"].spec.parent == "oakd_link"
    # relative pose = inv(T_G_parent) @ T_G_child
    T = np.linalg.inv(ex.frames["oakd_link"].T_global) @ ex.frames["oakd_left_optical"].T_global
    assert np.allclose(T[:3, 3] * 1000, [0.0, 37.5, 0.0])
    assert np.allclose(ex.frames["mic_0"].pose.xyz_mm, [32.5, 32.5, 0.0])
