"""Nav2 footprint (D-4): polygon validity, costmap consistency, padding, retired robot_radius."""

from __future__ import annotations

import numpy as np
import pytest
import synthetic
import yaml
from conftest import REPO

from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.generate import build_candidate, dump_yaml, plan_apply, sha256_text
from billiebot_onshape.model_checks import _outside_distance, _self_intersects, navigation_checks
from billiebot_onshape.validation import FAIL, PASS, WARN


def _setup(cfg):
    """Candidate apply plan computed against a LEGACY repository, so nav2_params.yaml is a pending change."""
    ex = compute_extraction(synthetic.raw_data(), cfg)
    geom = build_candidate(ex, True, [])
    text = dump_yaml(geom)
    root = cfg.repo_root
    plan, _ = plan_apply(root, text, REPO / "tools/onshape/ros_overlay", root / "billiebot_ws/src/billiebot_description", sha256_text(text))
    return ex, geom, plan


def test_polygon_validity_and_padding(legacy_cfg):
    cfg = legacy_cfg
    ex, geom, plan = _setup(cfg)
    nav = geom["navigation_geometry"]
    assert nav["margin_m"] == 0.0 and nav["footprint_padding"] == 0.01       # raw physical polygon + explicit Nav2 padding
    checks = {c.id: c for c in navigation_checks(ex, geom, plan)}
    for cid in ("NAV-04", "NAV-05", "NAV-06", "NAV-03", "NAV-07"):
        assert checks[cid].status == PASS, (cid, checks[cid].detail)
    assert checks["NAV-08"].status == PASS and "ObstacleFootprint" in checks["NAV-08"].detail   # D-11


def test_self_intersection_and_orientation_detection(legacy_cfg):
    cfg = legacy_cfg
    square = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    bowtie = np.array([[0, 0], [1, 1], [1, 0], [0, 1]], float)
    assert not _self_intersects(square) and _self_intersects(bowtie)
    ex, geom, plan = _setup(cfg)
    geom["navigation_geometry"]["footprint"] = geom["navigation_geometry"]["footprint"][::-1]   # clockwise
    assert {c.id: c for c in navigation_checks(ex, geom, plan)}["NAV-04"].status == FAIL


def test_outside_distance():
    square = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    assert _outside_distance(square, np.array([[0.5, 0.5]])) == 0.0
    assert _outside_distance(square, np.array([[1.2, 0.5]])) == pytest.approx(0.2)


def test_both_costmaps_identical_and_radius_retired(legacy_cfg):
    cfg = legacy_cfg
    ex, geom, plan = _setup(cfg)
    nav_change = next(c for c in plan if c.path.name == "nav2_params.yaml")
    data = yaml.safe_load(nav_change.new)
    loc = data["local_costmap"]["local_costmap"]["ros__parameters"]
    glo = data["global_costmap"]["global_costmap"]["ros__parameters"]
    assert loc["footprint"] == glo["footprint"] and loc["footprint_padding"] == glo["footprint_padding"] == 0.01
    assert "robot_radius" not in loc and "robot_radius" not in glo
    assert np.allclose(yaml.safe_load(loc["footprint"]), geom["navigation_geometry"]["footprint"], atol=5e-5)
    # a costmap that still sets robot_radius is detected
    bad = nav_change.new.replace("# robot_radius: 0.18", "robot_radius: 0.18", 1)
    nav_change.new = bad
    assert {c.id: c for c in navigation_checks(ex, geom, plan)}["NAV-03"].status == FAIL


def test_d11_critic_swap_is_exact_and_idempotent():
    from billiebot_onshape.errors import ConfigError
    from billiebot_onshape.generate import footprint_aware_controller

    from conftest import LEGACY_FIXTURE

    active = (LEGACY_FIXTURE / "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml").read_text()   # pre-D-11 file
    cand = footprint_aware_controller(active)
    assert footprint_aware_controller(cand) == cand
    data = yaml.safe_load(cand)["controller_server"]["ros__parameters"]["FollowPath"]
    assert "ObstacleFootprint" in data["critics"] and "BaseObstacle" not in data["critics"]
    assert data["ObstacleFootprint.scale"] == 0.02 and "BaseObstacle.scale" not in data
    old_crit = yaml.safe_load(active)["controller_server"]["ros__parameters"]["FollowPath"]["critics"]
    assert [c for c in data["critics"] if c != "ObstacleFootprint"] == [c for c in old_crit if c != "BaseObstacle"]  # others untouched
    with pytest.raises(ConfigError):
        footprint_aware_controller("controller_server: {}\n")


def test_footprint_check_sees_obstacles_the_centre_check_misses(legacy_cfg):
    cfg = legacy_cfg
    """STATIC geometric check (not an executed controller test): an obstacle 0.25 m ahead of base_link
    is outside the lethal region of a centre-cell check (inscribed radius + padding) but inside the
    footprint polygon, so only a footprint critic rejects the pose; likewise beside the front corners."""
    from billiebot_onshape.geometry import polygon_contains

    ex, geom, _ = _setup(cfg)
    nav = geom["navigation_geometry"]
    poly = np.asarray(nav["footprint"], float)
    lethal_centre_radius = nav["inscribed_radius"] + nav["footprint_padding"]
    for obstacle in ([0.25, 0.0], [0.27, 0.12], [-0.035, 0.0]):              # front, front-left corner, rear
        p = np.array([obstacle + [0.0]])
        assert np.linalg.norm(obstacle) > lethal_centre_radius or obstacle[0] < 0
        assert polygon_contains(poly, p)


def test_integrated_nav_checks_use_the_active_file(integrated_cfg):
    """Baseline: INTEGRATED repository - nothing pending, the active nav2_params.yaml is evaluated."""
    ex = compute_extraction(synthetic.raw_data(), integrated_cfg)
    geom = build_candidate(ex, True, [])
    checks = {c.id: c for c in navigation_checks(ex, geom, [])}
    assert checks["NAV-08"].status == PASS and checks["NAV-03"].status == PASS   # ObstacleFootprint active, no robot_radius
    assert checks["NAV-06"].status == FAIL   # synthetic CAD polygon != the active BillieBot polygon: a real difference
