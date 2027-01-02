"""E1: the two configuration owners of billiebot_safety (INC-4 stage A; SW §26.7, V2-CFG-001 to -004, V2-MOB-019)."""

import copy

import pytest
import yaml

from billiebot_common.config import pqr
from billiebot_common.config.resolver import ResolutionError, ResolverInputs, resolve_configuration
from conftest import (ENVELOPES, NOW, REGISTRY, SAFETY, acc_rec, accepted_file, dump, override_file, ovr_rec, pqr_doc)

# SW §26.7 proposed values, written out here independently of the owner files: id -> (value, unit, row, class).
SW_26_7 = {
    "safety.command_freshness_limit": (0.25, "s", "P-MOB-07", "EA"),
    "safety.lease_renewal_period": (0.10, "s", "P-SAF-01", "EA"),
    "safety.lease_validity": (0.30, "s", "P-SAF-02", "EA"),
    "safety.heartbeat_timeout": (2.0, "s", "P-HMI-01", "EA"),
    "safety.freshness.base_status": (0.5, "s", "P-SAF-03", "EA"),
    "safety.freshness.sensor_status": (3.0, "s", "P-SAF-03", "EA"),
    "safety.freshness.power_status": (2.0, "s", "P-SAF-03", "EA"),
    "safety.freshness.power_measurement": (1.0, "s", "P-SAF-03", "EA"),
    "safety.freshness.mission_status": (3.0, "s", "P-SAF-03", "EA"),
    "safety.freshness.node_status": (3.0, "s", "P-SAF-03", "EA"),
    "safety.freshness.scan": (0.5, "s", "P-NAV-04", "EA"),
    "safety.freshness.dog_state": (1.0, "s", "P-SAF-03", "EA"),
    "safety.freshness.estimator": (0.2, "s", "P-SAF-03", "EA"),
    "safety.freshness.pi_link": (3.0, "s", "P-SAF-03", "EA"),
    "safety.tracking.excess_ratio": (0.5, "1", "P-SAF-04", "EA"),
    "safety.tracking.excess_margin": (6.0, "counts/frame", "P-SAF-04", "EA"),
    "safety.tracking.time": (0.3, "s", "P-SAF-04", "EA"),
    "safety.no_motion.target": (6.0, "counts/frame", "P-MOB-18", "EA"),
    "safety.no_motion.measured": (1.0, "counts/frame", "P-MOB-18", "EA"),
    "safety.no_motion.time": (1.0, "s", "P-MOB-18", "EA"),
    "safety.uncommanded.measured": (3.0, "counts/frame", "P-MOB-18", "EA"),
    "safety.uncommanded.time": (0.3, "s", "P-MOB-18", "EA"),
    "safety.publisher_check_period": (1.0, "s", "P-SAF-05", "EA"),
    "safety.stop_confirmation_time": (3.0, "s", "P-SAF-06", "EA"),
    "timing.clock_offset_bound": (0.020, "s", "P-TIM-01", "EA"),
    "motion.wheel_speed_limit": (0.25, "m/s", "P-MOB-10", "RQ"),
    "motion.wheel_step_factor": (2.0, "1", "P-MOB-15", "RQ"),
    "envelope.normal.linear": (0.20, "m/s", "P-MOB-11", "RQ"),
    "envelope.normal.angular": (0.8, "rad/s", "P-MOB-11", "RQ"),
    "envelope.near_dog.linear": (0.10, "m/s", "P-MOB-12", "RQ"),
    "envelope.near_dog.angular": (0.5, "rad/s", "P-MOB-12", "RQ"),
    "envelope.near_dog.radius": (2.0, "m", "P-MOB-12", "RQ"),
    "envelope.manual.linear": (0.15, "m/s", "P-MOB-13", "RQ"),
    "envelope.manual.angular": (0.6, "rad/s", "P-MOB-13", "RQ"),
    "envelope.acceleration.linear": (0.5, "m/s^2", "P-MOB-14", "RQ"),
    "envelope.acceleration.angular": (1.5, "rad/s^2", "P-MOB-14", "RQ"),
    "proximity_hold.enter_distance": (0.6, "m", "P-NAV-06", "RQ"),
    "proximity_hold.release_distance": (0.9, "m", "P-NAV-06", "RQ"),
    "proximity_hold.release_time": (3.0, "s", "P-NAV-06", "RQ"),
    "localization.max_pose_age": (2.0, "s", "P-NAV-03", "RQ"),
    "localization.max_sigma_xy": (0.15, "m", "P-NAV-03", "RQ"),
    "localization.max_sigma_yaw": (0.15, "rad", "P-NAV-03", "RQ"),
}


def resolve(root, **kw):
    return resolve_configuration(ResolverInputs(root, now=NOW, use_default_paths=False, **kw))


def errors(root, **kw):
    with pytest.raises(ResolutionError) as e:
        resolve(root, **kw)
    return "\n".join(e.value.errors)


def test_every_owned_value_maps_to_its_design_row(repo_root):
    reg = yaml.safe_load((repo_root / REGISTRY).read_text())["parameters"]
    owned = {p for p, s in reg.items() if s["nominal"].get("owner") in ("safety_timing", "motion_envelopes")}
    assert owned == set(SW_26_7) | {"envelope.min_linear_speed"}
    eff = resolve(repo_root).effective
    for pid, (value, unit, row, cls) in SW_26_7.items():
        e, s = eff[pid], reg[pid]
        assert (e["value"], e["unit"], s["register"], s["change_class"], e["layer"]) == (value, unit, row, cls, "nominal"), pid
        # The clock offset decides on cross-host evidence only (SW §27); it is not an input of a motion decision.
        assert s["motion_relevant"] is (pid != "timing.clock_offset_bound") and s["required"], pid
        assert not (s["calibration_eligible"] or s["override_eligible"] or s.get("site_settable")), pid


def test_the_defaults_establish_limits_and_no_permission(repo_root):
    r = resolve(repo_root)
    st = r.identity["status"]
    assert r.effective["envelope.min_linear_speed"]["status"] == "NOT_ESTABLISHED"
    assert "min_speed_xy" not in r.nav2_overlay["controller_server"]["ros__parameters"]["FollowPath"]
    assert not [c for c, v in st["constraints"].items() if v["status"] == "VIOLATED"]
    assert not any(g["satisfied"] for g in st["calibration_gates"].values()) and len(st["calibration_gates"]) == 4
    q = st["qualification"]
    assert q["record_status"] == "RECORD_NOT_ESTABLISHED" and q["qualified_envelope"] is None and q["map_ids"] == []
    assert not q["manual_authorized"] and not q["mission_authorized"] and st["firmware_identity"] == "NOT_ESTABLISHED"


@pytest.mark.parametrize("rel, owner", [(SAFETY, "safety_timing"), (ENVELOPES, "motion_envelopes")])
def test_a_missing_owner_file_fails_resolution(root, rel, owner):
    (root / rel).unlink()
    assert f"owner {owner}: {rel} is missing" in errors(root)


@pytest.mark.parametrize("pid", sorted(SW_26_7))
def test_every_required_value_has_no_private_default(root, pid):
    rel = ENVELOPES if SW_26_7[pid][3] == "RQ" else SAFETY
    doc = yaml.safe_load((root / rel).read_text())
    del doc["parameters"][pid]
    dump(root / rel, doc)
    assert f"required parameter {pid} is missing" in errors(root)


@pytest.mark.parametrize("pid", ["safety.lease_validity", "safety.freshness.dog_state", "envelope.manual.linear",
                                 "proximity_hold.enter_distance", "motion.wheel_speed_limit"])
def test_no_other_layer_sets_a_safety_value(root, tmp_path, pid):
    value, unit, *_ = SW_26_7[pid]
    assert pid in errors(root, override=override_file(tmp_path, {pid: ovr_rec(value, unit=unit)}))
    assert pid in errors(root, accepted=accepted_file(tmp_path, {pid: acc_rec(value, unit=unit)}))


@pytest.mark.parametrize("rel, pid, value, constraint", [
    (SAFETY, "safety.command_freshness_limit", 0.30, "timing.freshness_lease_autostop"),
    (SAFETY, "safety.lease_validity", 0.50, "timing.freshness_lease_autostop"),
    (SAFETY, "safety.lease_renewal_period", 0.1001, "timing.lease_renewal"),
    (SAFETY, "safety.freshness.power_measurement", 2.1, "timing.power_measurement_within_status"),
    (SAFETY, "safety.no_motion.target", 3.0, "motion.no_motion_target_effective"),
    (ENVELOPES, "proximity_hold.enter_distance", 0.9, "proximity_hold.distances"),
    (ENVELOPES, "envelope.near_dog.radius", 0.9, "proximity_hold.distances"),
    (ENVELOPES, "envelope.manual.linear", 0.09, "envelope.near_dog_within_manual"),
])
def test_cross_parameter_limits(root, rel, pid, value, constraint):
    doc = yaml.safe_load((root / rel).read_text())
    doc["parameters"][pid]["value"] = value
    dump(root / rel, doc)
    assert constraint in errors(root)


def test_the_record_limits_reach_the_consumers(root, tmp_path):
    limits = {"speed": {"linear": {"value": 0.12, "unit": "m/s"}, "angular": {"value": 0.4, "unit": "rad/s"}},
              "acceleration": {"linear": {"value": 0.3, "unit": "m/s^2"}, "angular": {"value": 1.0, "unit": "rad/s^2"}}}
    def qualification(**env):
        p = dump(tmp_path / "pqr.yaml", pqr_doc(qualified_operating_envelope={**copy.deepcopy(limits), **env}))
        return resolve(root, pqr=p).identity["status"]["qualification"]
    assert qualification()["qualified_envelope"] == {"linear": 0.12, "angular": 0.4, "linear_acceleration": 0.3, "angular_acceleration": 1.0}
    assert qualification(acceleration=None)["qualified_envelope"] is None
    zero = {"linear": {"value": 0.0, "unit": "m/s"}, "angular": {"value": 0.4, "unit": "rad/s"}}
    q = qualification(speed=zero)
    assert q["qualified_envelope"] is None and q["prerequisites"]["qualified_operating_envelope"]["status"] == pqr.NOT_SATISFIED
