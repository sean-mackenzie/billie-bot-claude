"""Five-primitive collision model (D-7): plate identification, box derivation, validation checks."""

from __future__ import annotations

import math

import numpy as np
import pytest
import synthetic
from synthetic import T16, rz

from billiebot_onshape.collision import PLATE_AMBIGUOUS, PLATE_MISSING, PLATE_OK, plate_gap, primitives_overlap
from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.generate import PRIMITIVE_NAMES, build_candidate
from billiebot_onshape.geometry import box_corners
from billiebot_onshape.model_checks import collision_checks, navigation_checks
from billiebot_onshape.validation import FAIL, PASS, WARN

MM = 0.001


def _plate(ex, role):
    return next(p for p in ex.collision.plates if p.role == role)


def _occ(asm, iid):
    return next(o for o in asm["rootAssembly"]["occurrences"] if o["path"] == [iid])


def test_plates_identified_exactly_once_with_correct_boxes(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    bottom, top = _plate(ex, "bottom_plate"), _plate(ex, "top_plate")
    assert bottom.status == top.status == PLATE_OK
    assert bottom.part_name == "BillieBot - Chassis Base 3D Print" and top.part_name == "BillieBot - Chassis Top - Center Piece"
    assert np.allclose(bottom.size, [0.320, 0.270, 0.004]) and np.allclose(bottom.center, [0.120, 0.0, 0.022])
    assert np.allclose(top.size, [0.2325, 0.245, 0.004]) and np.allclose(top.center, [0.08375, 0.0, 0.146])
    assert np.allclose(bottom.rpy, 0) and bottom.aligned and top.aligned
    checks = {c.id: c for c in collision_checks(ex)}
    for cid in ("COL-01-bottom_plate", "COL-01-top_plate", "COL-02-bottom_plate", "COL-02-top_plate", "COL-03-bottom_plate",
                "COL-04", "COL-05", "COL-06", "COL-07", "COL-08", "COL-09-left", "COL-09-right", "COL-10", "COL-11"):
        assert checks[cid].status == PASS, (cid, checks[cid].detail)


def test_occurrence_transform_applied_exactly_once(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    top = _plate(ex, "top_plate")
    rec = top.component
    corners = (rec.T_base[:3, :3] @ box_corners(rec.bbox_low, rec.bbox_high).T).T + rec.T_base[:3, 3]   # chassis == base_link
    assert np.allclose(top.extents_min, corners.min(axis=0)) and np.allclose(top.extents_max, corners.max(axis=0))
    # part-local dims (245 x 232.5 in the part's own frame) differ from the chassis-frame extents (232.5 x 245)
    assert np.allclose(rec.bbox_high - rec.bbox_low, [0.245, 0.2325, 0.004])
    prim = ex.collision.primitive("chassis_top_plate_collision")
    assert np.allclose(prim.xyz, top.center) and np.allclose(prim.T_base[:3, 3], top.center)


def test_missing_plate_reported_and_blocks(cfg):
    def mutate(asm):
        next(i for i in asm["rootAssembly"]["instances"] if i["id"] == "Itop")["name"] = "Some Other Plate <1>"
        return asm

    raw = synthetic.raw_data(mutate)
    el = next(iter(raw.metadata))
    next(i for i in raw.metadata[el]["items"] if i["partId"] == "Ptop")["properties"][0]["value"] = "Some Other Plate"
    ex = compute_extraction(raw, cfg)
    assert _plate(ex, "top_plate").status == PLATE_MISSING
    checks = {c.id: c for c in collision_checks(ex)}
    assert checks["COL-01-top_plate"].status == FAIL and checks["COL-04"].status == FAIL
    assert ex.collision.primitive("chassis_top_plate_collision") is None


def test_ambiguous_plate_is_never_chosen_arbitrarily(cfg):
    def mutate(asm):
        asm["rootAssembly"]["instances"].append(dict(next(i for i in asm["rootAssembly"]["instances"] if i["id"] == "Itop"),
                                                     id="Itop2", name="BillieBot - Chassis Top - Center Piece <2>"))
        asm["rootAssembly"]["occurrences"].append({"path": ["Itop2"], "transform": T16(rz(math.pi / 2), (47.5, 0, 200)),
                                                   "fixed": False, "hidden": False})
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    top = _plate(ex, "top_plate")
    assert top.status == PLATE_AMBIGUOUS and len(top.candidates) == 2
    assert {c.id: c for c in collision_checks(ex)}["COL-01-top_plate"].status == FAIL
    # an explicit occurrence selector resolves it
    cfg.components["collision"]["plates"][1]["select"]["occurrence"] = "* <1>"
    assert _plate(compute_extraction(synthetic.raw_data(mutate), cfg), "top_plate").status == PLATE_OK


def test_rotated_plate_gets_an_oriented_box_and_review_flag(cfg):
    def mutate(asm):
        _occ(asm, "Itop")["transform"] = T16(rz(math.pi / 2 + math.radians(10)), (47.5, 0, 144))
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    top = _plate(ex, "top_plate")
    assert not top.aligned and top.misalignment_deg == pytest.approx(10.0, abs=1e-6)
    assert top.rpy[2] == pytest.approx(math.radians(100))                       # box axes = part axes
    assert np.allclose(top.size, [0.245, 0.2325, 0.004])                         # part-frame extents, not an inflated AABB
    assert {c.id: c for c in collision_checks(ex)}["COL-03-top_plate"].status == WARN


def test_ground_clearance_and_open_volume(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    gap = plate_gap(ex.collision)
    assert gap["separation_m"] == pytest.approx(0.120)
    def sink(asm):
        _occ(asm, "Ichassis")["transform"] = T16(rz(math.pi / 2), (120, 0, -36))   # plate below the ground plane
        return asm
    checks = {c.id: c for c in collision_checks(compute_extraction(synthetic.raw_data(sink), cfg))}
    assert checks["COL-05"].status == FAIL


def test_crosscheck_detects_inconsistent_brep(cfg):
    raw = synthetic.raw_data()
    key = next(k for k in raw.body_details if k.part_id == "Ptop")
    raw.body_details[key] = synthetic.plate_body_details((-122.5, -152.5, 0), (122.5, 80, 6))   # faces say 6 mm thick
    checks = {c.id: c for c in collision_checks(compute_extraction(raw, cfg))}
    assert checks["COL-02-top_plate"].status == FAIL


def test_wheel_cylinders_and_caster_sphere(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    names = [p.name for p in ex.collision.primitives]
    assert sorted(names) == sorted(PRIMITIVE_NAMES) and len(names) == 5
    assert [p.name for p in ex.collision.primitives if p.link == "chassis"] == ["chassis_bottom_plate_collision", "chassis_top_plate_collision"]
    left = ex.collision.primitive("left_wheel_collision")
    assert left.type == "cylinder" and left.radius == pytest.approx(0.034) and left.length == pytest.approx(0.026)
    assert abs(left.T_base[:3, 2] @ np.array([0, 1, 0])) == pytest.approx(1.0)        # axis along the axle (base Y)
    caster = ex.collision.primitive("caster_wheel_collision")
    assert caster.type == "sphere" and np.allclose(caster.xyz, 0) and np.allclose(caster.T_base[:3, 3], [0.240, 0, -0.022])
    for prim in (left, ex.collision.primitive("right_wheel_collision")):
        assert prim.T_base[2, 3] - prim.radius == pytest.approx(-0.034)                    # common contact plane
    assert caster.T_base[2, 3] - caster.radius == pytest.approx(-0.034)


def test_overlap_detection(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    plate = ex.collision.primitive("chassis_bottom_plate_collision")
    wheel = ex.collision.primitive("left_wheel_collision")
    assert not primitives_overlap(plate, wheel)
    wheel.T_base = wheel.T_base.copy()
    wheel.T_base[:3, 3] = [0.1, 0.0, 0.03]
    assert primitives_overlap(plate, wheel)


def test_candidate_contains_five_primitives_and_no_enclosing_box(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    geom = build_candidate(ex, True, [])
    prims = geom["collision_geometry"]["primitives"]
    assert sorted(prims) == sorted(PRIMITIVE_NAMES)
    assert all(p["size"][2] == pytest.approx(0.004) for p in prims.values() if p["type"] == "box")
    assert prims["chassis_top_plate_collision"]["source"]["part_name"] == "BillieBot - Chassis Top - Center Piece"
    assert prims["chassis_top_plate_collision"]["source"]["onshape_version_id"] == synthetic.VID
    assert geom["visual_geometry"]["chassis"]["boxes"] == ["chassis_bottom_plate_collision", "chassis_top_plate_collision"]


def test_footprint_is_independent_of_the_collision_primitives(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    from billiebot_onshape.geometry import polygon_contains

    lidar = next(c for c in ex.components if c.label == "RPLidar A1")
    pts = (lidar.T_base[:3, :3] @ box_corners(lidar.bbox_low, lidar.bbox_high).T).T + lidar.T_base[:3, 3]
    assert not any(p.contains_base(pts).all() for p in ex.collision.primitives)   # LiDAR is not collision geometry ...
    assert polygon_contains(ex.mobility.footprint.polygon, pts)                     # ... but the footprint covers it
    nav = {c.id: c for c in navigation_checks(ex, build_candidate(ex, True, []), [])}
    assert nav["NAV-04"].status == PASS and nav["NAV-05"].status == PASS
