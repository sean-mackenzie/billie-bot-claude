"""Assembly parsing, connector resolution and frame mapping on the synthetic assembly."""

from __future__ import annotations

import copy

import numpy as np
import pytest
import synthetic
from synthetic import cs

from billiebot_onshape.assembly import AssemblyModel
from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.frames import AMBIGUOUS, INVALID, OPTIONAL_MISSING, OPTIONAL_PRESENT, REQUIRED_MISSING, REQUIRED_PRESENT


def test_root_and_part_owned_connectors_resolve(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    base = ex.frames["base_link"]
    assert base.status == REQUIRED_PRESENT and base.connector.owner_path == ()
    lidar = ex.frames["laser_frame"]
    assert lidar.connector.owner_names == ("RPLidar_A1 <1>",)
    assert np.allclose(lidar.pose.xyz_mm, [134.0, 0.0, 218.0]) and np.allclose(lidar.pose.rpy_deg, 0.0, atol=1e-9)


def test_nested_subassembly_connector_uses_root_relative_occurrence(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    caster = ex.frames["caster_wheel"]
    assert caster.connector.owner_path == ("Isub", "Imount")
    assert np.allclose(caster.pose.xyz_mm, [240.0, 0.0, -22.0])
    sub_conn = [c for c in ex.model.connectors if c.scope == "subassembly"]
    assert [c.name for c in sub_conn] == ["Mate connector 1"]
    # sub-assembly connector at the sub-assembly origin resolves through the sub-assembly occurrence
    assert np.allclose(sub_conn[0].T_global[:3, 3] * 1000, [240.0, 0.0, 1.0])


def test_part_studio_connectors_named_via_features(cfg):
    def mutate(asm):
        part = next(p for p in asm["parts"] if p["partId"] == "Plidar")
        part["mateConnectors"] = [{"featureId": "FpsMC", "mateConnectorCS": cs((0, 0, 21), (0, 1, 0), (0, 0, 1))}]
        return asm

    raw = synthetic.raw_data(mutate)
    model = AssemblyModel.from_definition(raw.assembly, {(synthetic.DID, synthetic.PEID, "default"): {"FpsMC": "frame_ps_lidar"}})
    rec = [c for c in model.connectors if c.scope == "part"]
    assert len(rec) == 1 and rec[0].name == "frame_ps_lidar"
    assert np.allclose(rec[0].T_global[:3, 3] * 1000, [134.0, 0.0, 218.0])
    unnamed = AssemblyModel.from_definition(raw.assembly)
    assert "name unresolved" in [c for c in unnamed.connectors if c.scope == "part"][0].error


def test_repeated_subassembly_instances_are_distinct_and_ambiguous(cfg):
    def mutate(asm):
        root = asm["rootAssembly"]
        inst = copy.deepcopy(next(i for i in root["instances"] if i["id"] == "Isub"))
        inst.update({"id": "Isub2", "name": "SubAssm_CasterWheel <2>"})
        root["instances"].append(inst)
        for occ in [o for o in root["occurrences"] if o["path"][0] == "Isub"]:
            dup = copy.deepcopy(occ)
            dup["path"][0] = "Isub2"
            dup["transform"][3] -= 0.05  # 50 mm further back
            root["occurrences"].append(dup)
        return asm

    from billiebot_onshape.validation import WARN, run_validation

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    subs = [c for c in ex.model.connectors if c.name == "Mate connector 1"]
    assert len(subs) == 2 and subs[0].owner_path != subs[1].owner_path
    assert not np.allclose(subs[0].T_global, subs[1].T_global)
    frm03 = next(c for c in run_validation(ex) if c.id == "FRM-03")
    assert frm03.status == WARN and "Mate connector 1" in frm03.detail
    # Repeated part occurrences of the same part are separate components (no merging, no double count).
    walls = [r for r in ex.components if r.occurrence.instance.part_id == "Pcw"]
    assert len(walls) == 2


def test_duplicate_mapped_connector_is_ambiguous_then_selectable(cfg):
    def mutate(asm):
        feats = asm["rootAssembly"]["features"]
        dup = copy.deepcopy(next(f for f in feats if f["featureData"]["name"] == "frame_imu_link"))
        dup["id"] = "Fdup"
        dup["featureData"]["occurrence"] = ["Ichassis"]
        feats.append(dup)
        return asm

    raw = synthetic.raw_data(mutate)
    ex = compute_extraction(raw, cfg)
    assert ex.frames["imu_link"].status == AMBIGUOUS
    cfg.frame_by_ros("imu_link").occurrence = "IMU *"
    ex2 = compute_extraction(raw, cfg)
    assert ex2.frames["imu_link"].status == REQUIRED_PRESENT


def test_missing_required_and_optional(cfg):
    def mutate(asm):
        asm["rootAssembly"]["features"] = [f for f in asm["rootAssembly"]["features"]
                                           if f["featureData"].get("name") not in ("frame_oakd_link", "frame_oakd_link_optical")]
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    assert ex.frames["oakd_link"].status == REQUIRED_MISSING and ex.frames["oakd_link"].T_parent is None
    assert ex.frames["speaker_link"].status == OPTIONAL_MISSING
    assert ex.frames["mic_0"].status == OPTIONAL_PRESENT
    # The optical child of a missing body is neither measured nor derived from nothing.
    assert ex.frames["oakd_link_optical"].T_global is None


def test_excluded_hardware_frames_are_not_applicable(cfg):
    from billiebot_onshape.frames import EXCLUDED

    ex = compute_extraction(synthetic.raw_data(), cfg)
    for name in ("noir_link", "noir_link_optical"):
        assert ex.frames[name].status == EXCLUDED and ex.frames[name].T_global is None  # not required, not derived


def test_unknown_connector_reported_not_mapped(cfg):
    def mutate(asm):
        asm["rootAssembly"]["features"].append({"id": "Fx", "featureType": "mateConnector", "suppressed": False,
                                                "featureData": {"name": "frame_mystery", "occurrence": ["Ichassis"],
                                                                "mateConnectorCS": cs((0, 0, 0), (1, 0, 0), (0, 0, 1))}})
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    row = next(r for r in ex.inventory if r.connector.name == "frame_mystery")
    assert row.classification == "unmapped_frame" and row.ros_frame is None


def test_unresolved_ownership_never_becomes_identity(cfg):
    def mutate(asm):
        feat = next(f for f in asm["rootAssembly"]["features"] if f["featureData"].get("name") == "frame_laser_frame")
        feat["featureData"]["occurrence"] = ["DoesNotExist"]
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    res = ex.frames["laser_frame"]
    assert res.status == INVALID and res.T_global is None and res.pose is None
    assert "unresolved ownership" in res.connector.error


def test_left_handed_connector_rejected(cfg):
    def mutate(asm):
        feat = next(f for f in asm["rootAssembly"]["features"] if f["featureData"].get("name") == "frame_imu_link")
        feat["featureData"]["mateConnectorCS"]["yAxis"] = [0.0, -1.0, 0.0]  # y = -(z x x): left-handed
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    assert ex.frames["imu_link"].status == INVALID
    assert "reflection" in ex.frames["imu_link"].connector.error


def test_stationary_wheel_reference_ignores_cad_spin(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    left, right = ex.frames["left_wheel"], ex.frames["right_wheel"]
    assert left.owner_rigid is False and right.owner_rigid is False
    assert left.cad_spin_about_axis_deg == pytest.approx(-37.0) and right.cad_spin_about_axis_deg == pytest.approx(81.0)
    # Nominal orientation regardless of the spin: left x fwd, y down, z left; right x fwd, y up, z right.
    assert np.allclose(left.pose.R, [[1, 0, 0], [0, 0, 1], [0, -1, 0]], atol=1e-12)
    assert np.allclose(right.pose.R, [[1, 0, 0], [0, 0, -1], [0, 1, 0]], atol=1e-12)
    assert np.allclose(left.pose.rpy_deg, [-90, 0, 0]) and np.allclose(right.pose.rpy_deg, [90, 0, 0])


def test_rigidity_analysis(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    m = ex.model
    assert m.is_rigid(("Ichassis",)) and m.is_rigid(("Ilidar",)) and m.is_rigid(("Isub", "Imount")) and m.is_rigid(("Isub",))
    assert not m.is_rigid(("Ihub1",)) and not m.is_rigid(("Iwheel1",)) and not m.is_rigid(("Isub", "Icw"))


def test_suppressed_connector_treated_as_missing(cfg):
    def mutate(asm):
        next(f for f in asm["rootAssembly"]["features"] if f["featureData"].get("name") == "frame_mic_link")["suppressed"] = True
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    assert ex.frames["mic_link"].status == REQUIRED_MISSING
    assert "suppressed" in ex.frames["mic_link"].notes[0]
