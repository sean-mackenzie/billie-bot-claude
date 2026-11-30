"""Mass properties: provenance, aggregation, parallel-axis theorem and completeness."""

from __future__ import annotations

import math

import numpy as np
import pytest
import synthetic

from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.mass import RigidBody, combine, transform_body
from billiebot_onshape.transforms import make_transform, rot_z
from billiebot_onshape.validation import FAIL, PASS, WARN, run_validation


def _by(ex, name):
    return next(r for r in ex.components if r.occurrence.name_path == name)


def test_override_and_material_provenance(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    chassis = _by(ex, "BillieBot - Chassis Base 3D Print <1>")
    assert chassis.mass_source == "explicit_override" and chassis.mass_kg == pytest.approx(0.3)
    assert chassis.mass_plain_kg == 0.0 and chassis.confidence == "medium"
    assert "uniform density" in chassis.com_inertia_basis
    spacer = _by(ex, "M5_Spacer_10mmOD_120mmLong <1>")
    assert spacer.mass_source == "cad_material" and spacer.material == "Aluminum - 6061"
    assert spacer.density_kg_m3 == 2720.0 and spacer.density_source == "material" and spacer.confidence == "high"
    lidar = _by(ex, "RPLidar_A1 <1>")
    assert lidar.mass_source == "explicit_override" and lidar.confidence == "low"
    assert lidar.density_source.startswith("implied")


def _without_mass(raw, pid):
    """Simulate an included part whose mass is missing in CAD (no material, no override)."""
    el = next(iter(raw.mass_override))
    body = raw.mass_override[el]["bodies"][pid]
    body.update({"mass": [0.0] * 3, "hasMass": False, "massMissingCount": 1})
    item = next(i for i in raw.metadata[el]["items"] if i["partId"] == pid)
    item["properties"] = [p for p in item["properties"] if p["name"] != "Mass"] + [
        {"name": "Mass", "value": None, "computedPropertyError": "No material assigned."}]
    return raw


def test_missing_mass_is_missing_not_zero(cfg):
    ex = compute_extraction(_without_mass(synthetic.raw_data(), "Phub"), cfg)
    hub = _by(ex, "JGA25_ShaftMount <1>")
    assert hub.mass_source == "missing" and hub.mass_kg is None
    assert any("No material assigned" in n for n in hub.notes)
    assert "JGA25_ShaftMount <1>" in ex.mass.missing_parts and not ex.mass.complete
    checks = {c.id: c for c in run_validation(ex)}
    assert checks["MASS-06"].status == FAIL  # an INCLUDED part without mass is not an accepted omission


def test_corrected_override_masses_and_both_hub_occurrences(cfg):
    from billiebot_onshape.model_checks import mass_model_checks

    ex = compute_extraction(synthetic.raw_data(), cfg)
    hubs = [r for r in ex.components if r.occurrence.name_path.startswith("JGA25_ShaftMount")]
    assert sorted((h.occurrence.name_path, h.mass_kg, h.link) for h in hubs) == [
        ("JGA25_ShaftMount <1>", pytest.approx(0.030), "left_wheel"), ("JGA25_ShaftMount <2>", pytest.approx(0.030), "right_wheel")]
    assert _by(ex, "GeekPi PD Board <1>").mass_kg == pytest.approx(0.060) and _by(ex, "GeekPi PD Board <1>").mass_source == "explicit_override"
    checks = {c.id: c for c in mass_model_checks(ex)}
    assert checks["MASS-08"].status == PASS and checks["MASS-09"].status == PASS
    # Each hub counted exactly once: the wheel link = wheel 0.034 + hub 0.030.
    assert ex.mass.links["left_wheel"].body.mass == pytest.approx(0.064) and ex.mass.links["right_wheel"].body.mass == pytest.approx(0.064)


def test_confirmed_mass_mismatch_or_omitted_occurrence_fails(cfg):
    from billiebot_onshape.model_checks import mass_model_checks

    raw = synthetic.raw_data()
    el = next(iter(raw.mass_override))
    raw.mass_override[el]["bodies"]["Ppd"]["mass"] = [0.23] * 3          # the superseded PD board value
    checks = {c.id: c for c in mass_model_checks(compute_extraction(raw, cfg))}
    assert checks["MASS-08"].status == FAIL
    def drop_hub(asm):
        asm["rootAssembly"]["instances"] = [i for i in asm["rootAssembly"]["instances"] if i["id"] != "Ihub2"]
        asm["rootAssembly"]["occurrences"] = [o for o in asm["rootAssembly"]["occurrences"] if o["path"] != ["Ihub2"]]
        asm["rootAssembly"]["features"] = [f for f in asm["rootAssembly"]["features"]
                                           if f["featureData"].get("name") not in ("frame_right_wheel", "datum_right_axle", "SM right", "dof_right_wheel")]
        return asm
    checks = {c.id: c for c in mass_model_checks(compute_extraction(synthetic.raw_data(drop_hub), cfg))}
    assert checks["MASS-08"].status == FAIL and "1 occurrence" in checks["MASS-08"].detail


def test_provenance_fallback_without_metadata(cfg):
    raw = synthetic.raw_data()
    raw.metadata.clear()
    ex = compute_extraction(raw, cfg)
    assert _by(ex, "RPLidar_A1 <1>").mass_source == "explicit_override"
    assert _by(ex, "M5_Spacer_10mmOD_120mmLong <1>").mass_source == "cad_material"
    assert _by(ex, "M5_Spacer_10mmOD_120mmLong <1>").material is None  # unknown, not invented


def test_parallel_axis_theorem_analytic():
    # Two 1 kg point-like cubes (side 0.1 m) at x = +/-1 m: Iyy = Izz = 2*(I_c + m d^2).
    ic = 1.0 * (0.01 + 0.01) / 12.0
    a = RigidBody(1.0, np.array([1.0, 0, 0]), np.eye(3) * ic)
    b = RigidBody(1.0, np.array([-1.0, 0, 0]), np.eye(3) * ic)
    c = combine([a, b])
    assert c.mass == 2.0 and np.allclose(c.com, 0)
    assert c.inertia[0, 0] == pytest.approx(2 * ic)
    assert c.inertia[1, 1] == pytest.approx(2 * (ic + 1.0)) and c.inertia[2, 2] == pytest.approx(2 * (ic + 1.0))


def test_com_and_inertia_transformation():
    I_local = np.diag([1.0, 2.0, 3.0])
    T = make_transform(rot_z(math.pi / 2), [1.0, 0.0, 0.0])
    body = transform_body(2.0, np.array([0.5, 0.0, 0.0]), I_local, T)
    assert np.allclose(body.com, [1.0, 0.5, 0.0])
    assert np.allclose(np.diag(body.inertia), [2.0, 1.0, 3.0])  # x and y swap under a 90 deg yaw


def test_aggregate_matches_assembly_endpoint_and_detects_mismatch(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    total = ex.mass.total_cad
    asm = {"mass": [total.mass] * 3, "centroid": list(total.com) * 3, "inertia": list(total.inertia.reshape(-1)) * 3,
           "massMissingCount": 0}
    raw = synthetic.raw_data()
    raw.assembly_mass = asm
    checks = {c.id: c for c in run_validation(compute_extraction(raw, cfg))}
    assert checks["MASS-AGG-01"].status == PASS and checks["MASS-AGG-02"].status == PASS and checks["MASS-AGG-03"].status == PASS
    assert checks["MASS-07"].status == PASS
    raw.assembly_mass = dict(asm, mass=[total.mass + 0.05] * 3)
    checks = {c.id: c for c in run_validation(compute_extraction(raw, cfg))}
    assert checks["MASS-AGG-01"].status == FAIL


def test_no_double_counting_and_link_assignment(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    ms = ex.mass
    assert sum(lm.body.mass for lm in ms.links.values()) == pytest.approx(ms.total_cad.mass)
    # The caster sub-assembly occurrence itself carries no mass; only its two parts do.
    names = [p for lm in ms.links.values() for p in lm.parts]
    assert len(names) == len(set(names))
    assert not any(n == "SubAssm_CasterWheel <1>" for n in names)
    assert ms.links["caster_wheel"].parts == ["SubAssm_CasterWheel <1>/Caster_Wheel <1>"]
    assert "SubAssm_CasterWheel <1>/Caster_WheelMount <1>" in ms.links["chassis"].parts
    # Wheel link (wheel + hub): COM on the axle line (link z) despite arbitrary CAD spin angles, and
    # displaced inboard along the axle because the hub sits inside the wheel.
    com = ms.links["left_wheel"].body.com
    assert np.allclose(com[:2], [0.0, 0.0], atol=1e-9) and com[2] < 0
    assert np.allclose(ms.links["right_wheel"].body.com, com, atol=1e-9)  # mirror-symmetric in their own frames


def test_supplemental_mass_null_not_counted_and_defined_added(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    base_total = sum(lm.body.mass for lm in ex.mass.links.values())
    included = [i for i in cfg.supplemental["items"] if i.get("include", True)]
    # D-5: omitted minor hardware is an accepted omission - never an invented mass, never "undefined"
    assert len(ex.mass.supplemental_accepted) == len(included) and not ex.mass.supplemental_undefined
    assert ex.mass.complete and sum(lm.body.mass for lm in ex.mass.links.values()) == pytest.approx(ex.mass.total_cad.mass)
    cfg.supplemental["items"][0].update({"mass_kg": 0.05, "position_m": [0.1, 0.0, 0.05], "source": "measured"})
    ex2 = compute_extraction(synthetic.raw_data(), cfg)
    assert sum(lm.body.mass for lm in ex2.mass.links.values()) == pytest.approx(base_total + 0.05)  # mechanism retained
    assert ex2.mass.total_cad.mass == pytest.approx(ex.mass.total_cad.mass)  # CAD total stays CAD-only
    checks = {c.id: c for c in run_validation(ex2)}
    assert checks["MASS-04"].status == PASS and checks["MASS-05"].status == PASS and checks["MASS-06"].status == PASS


def test_supplemental_without_disposition_is_undefined(cfg):
    item = cfg.supplemental["items"][0]
    item.pop("disposition", None)
    item.update({"mass_kg": 0.05, "position_m": [0, 0, 0], "source": None})   # no source -> not usable
    ex = compute_extraction(synthetic.raw_data(), cfg)
    assert any(i is item for i in ex.mass.supplemental_undefined) and not ex.mass.complete
    checks = {c.id: c for c in run_validation(ex)}
    assert checks["MASS-05"].status == WARN


def test_implausible_density_flagged(cfg):
    raw = synthetic.raw_data()
    el = next(iter(raw.mass_override))
    body = raw.mass_override[el]["bodies"]["Pimu"]
    body["mass"] = [0.5, 0.5, 0.5]  # 0.5 kg in a 32x27x7 mm board
    for item in raw.metadata[el]["items"]:
        if item["partId"] == "Pimu":
            next(p for p in item["properties"] if p["name"] == "Mass")["value"]["override"] = 0.5
    checks = {c.id: c for c in run_validation(compute_extraction(raw, cfg))}
    assert checks["MASS-03"].status == WARN and "IMU <1>" in checks["MASS-03"].detail
