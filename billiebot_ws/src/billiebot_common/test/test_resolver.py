"""E1 tests of the launch-time configuration resolver (SW §26.4, §26.5; #95, #96).

All inputs are synthetic (see conftest.py); results establish software behaviour only (E1).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math

import pytest
import yaml

from billiebot_common.config import calibration_layers as cl
from billiebot_common.config import constraints, identity
from billiebot_common.config.overrides import OverrideExpiryMonitor
from billiebot_common.config.resolver import (ResolutionError, ResolverInputs, clear_outputs, resolve_and_write,
                                              resolve_configuration, write_outputs)

from conftest import (ENVELOPE_VALUES, ENVELOPES, GEOM, NOW, SAFETY, SAFETY_VALUES, acc_rec, accepted_file, dump, ovr_rec,
                      override_file, v2_file)


PINNED_DIGEST = "863a8873ff5867d86422e0d291fd481773e1c17dac8d55817449a4e4205371c3"


def resolve(root, **kw):
    kw.setdefault("now", NOW)
    return resolve_configuration(ResolverInputs(root, **kw))


def errors_of(root, **kw) -> str:
    with pytest.raises(ResolutionError) as exc:
        resolve(root, **kw)
    return "\n".join(exc.value.errors)


# ---------------------------------------------------------------------------- 1 precedence
def test_nominal_only(full_root):
    res = resolve(full_root)
    eff = res.effective
    assert eff["drive.wheel_radius"]["value"] == 0.034 and eff["drive.wheel_radius"]["layer"] == "nominal"
    assert eff["drive.wheel_separation"]["value"] == 0.31
    assert eff["power.battery_divider_ratio"]["value"] == 6.0
    assert eff["power.adc_reference_voltage"]["value"] == 5.0
    assert eff["firmware.motor_nano.auto_stop_interval"]["value"] == 0.5
    assert eff["envelope.normal.linear"]["value"] == 0.20


def test_precedence_override_over_accepted_over_nominal(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321),
                                   "drive.wheel_radius": acc_rec(0.0335, procedure="CAL-ODOM-01")})
    ovr = override_file(tmp_path, {"drive.wheel_separation": ovr_rec(0.333)})
    eff = resolve(full_root, accepted=acc, override=ovr).effective
    assert (eff["drive.wheel_separation"]["value"], eff["drive.wheel_separation"]["layer"]) == (0.333, "temporary_override")
    assert (eff["drive.wheel_separation"]["base_value"], eff["drive.wheel_separation"]["base_layer"]) == (0.321, "accepted_calibration")
    assert (eff["drive.wheel_radius"]["value"], eff["drive.wheel_radius"]["layer"]) == (0.0335, "accepted_calibration")
    assert eff["drive.encoder_counts_per_wheel_rev"]["layer"] == "nominal"


# ---------------------------------------------------------------------------- 5 provenance
def test_provenance_per_value(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321, record_id="CAL-ODOM-02-test")})
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035)})
    eff = resolve(full_root, accepted=acc, override=ovr).effective
    sep = eff["drive.wheel_separation"]
    assert sep["accepted"]["procedure"] == "CAL-ODOM-02" and sep["accepted"]["evidence"] == "synthetic-test-fixture"
    assert sep["accepted"]["record_id"] == "CAL-ODOM-02-test" and sep["nominal"] == 0.31
    assert sep["source"]["file"] == GEOM and sep["source"]["key"] == "drive_geometry.wheel_separation.value"
    rad = eff["drive.wheel_radius"]
    assert rad["override"]["author"] == "test" and rad["override"]["expires_utc"].startswith("2027-01-10T18:00")
    assert eff["power.battery_divider_ratio"]["source"]["owner"] == "registry"
    assert eff["envelope.normal.linear"]["source"]["file"] == ENVELOPES
    for pid, rec in eff.items():
        assert rec["change_class"] in ("RT", "RS", "RQ", "EA"), pid


def test_battery_authority_is_the_sensor_nano_path_not_the_legacy_copies(repo_root):
    reg = cl.load_registry(repo_root)
    for pid in ("power.battery_divider_ratio", "power.adc_reference_voltage"):
        spec = reg["parameters"][pid]
        assert spec["nominal"]["owner"] == "registry" and "Sensor Nano" in spec["nominal"]["provenance"]
        assert spec["consumers"] == []
        files = [c["file"] for c in spec["legacy_copies"]]
        # V2-MOB-018 / OD-INC3-01: the Motor Nano battery copies were removed with their consumer.
        assert files == ["billiebot_ws/src/billiebot_sensor_tests/config/sensor_bench.yaml"]
    assert reg["parameters"]["power.battery_divider_ratio"]["nominal"]["value"] == 6.0
    assert reg["parameters"]["power.adc_reference_voltage"]["nominal"]["value"] == 5.0


def test_diverging_legacy_copy_is_only_a_warning(full_root):
    p = full_root / "billiebot_ws/src/billiebot_sensor_tests/config/sensor_bench.yaml"
    p.write_text(p.read_text().replace("divider_ratio: 6.0", "divider_ratio: 5.7"))
    res = resolve(full_root)
    assert res.effective["power.battery_divider_ratio"]["value"] == 6.0
    assert any("legacy copy" in w and "not authoritative" in w for w in res.warnings)


# ------------------------------------------------------------- 2/3/4 identity determinism, sensitivity, split
def test_identity_is_deterministic(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    a = resolve(full_root, accepted=acc).identity
    b = resolve(full_root, accepted=acc).identity
    assert a == b
    d1 = write_outputs(resolve(full_root, accepted=acc), tmp_path / "out1")
    d2 = write_outputs(resolve(full_root, accepted=acc), tmp_path / "out2")
    for name in ("identity.json", "effective_config.yaml", "ros/motor_nano_driver.yaml", "nav2_overlay.yaml"):
        assert (d1 / name).read_bytes() == (d2 / name).read_bytes(), name


def test_identity_contains_no_paths_or_resolution_time(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035)})
    text = json.dumps(resolve(full_root, accepted=acc, override=ovr).identity)
    assert str(tmp_path) not in text and str(full_root) not in text
    assert NOW.isoformat() not in text


@pytest.mark.parametrize("change", ["accepted", "override", "envelope", "host_role", "nominal_source"])
def test_identity_is_sensitive_to_each_input(full_root, tmp_path, change):
    base = resolve(full_root).identity
    kw = {}
    if change == "accepted":
        kw["accepted"] = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    elif change == "override":
        kw["override"] = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035)})
    elif change == "envelope":
        dump(full_root / ENVELOPES, v2_file("motion_envelopes", ENVELOPE_VALUES,
                                            envelope__normal__linear={"value": 0.19, "unit": "m/s"}))
    elif change == "host_role":
        kw["host_role"] = "jetson"
    elif change == "nominal_source":
        p = full_root / GEOM
        p.write_text(p.read_text() + "\n# comment-only change of a nominal owner file\n")
    new = resolve(full_root, **kw).identity
    assert new["configuration_sha256"] != base["configuration_sha256"]
    shared_changes = {"accepted", "envelope", "nominal_source", "override"}  # an override changes effective values
    assert (new["shared_sha256"] != base["shared_sha256"]) == (change in shared_changes)
    assert (new["host_sha256"] != base["host_sha256"]) == (change in {"override", "host_role"})
    motion_changes = {"accepted", "envelope"}
    assert (new["motion_relevant_sha256"] != base["motion_relevant_sha256"]) == (change in motion_changes)


# ---------------------------------------------- INC1-F02 shared (effective) compatibility identity
def test_identical_effective_configuration_has_one_shared_identity(full_root):
    jetson, pi = resolve(full_root, host_role="jetson").identity, resolve(full_root, host_role="pi").identity
    assert jetson["shared_sha256"] == pi["shared_sha256"], "legitimate host differences are not incompatibilities"
    assert jetson["host_sha256"] != pi["host_sha256"]


def test_override_on_one_host_only_is_detected(full_root, tmp_path):
    """Regression of INC1-F02: a wheel-radius override on the Jetson only gave equal shared identities."""
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035)})
    jetson = resolve(full_root, host_role="jetson", override=ovr).identity
    pi = resolve(full_root, host_role="pi").identity
    assert jetson["shared_sha256"] != pi["shared_sha256"], "divergent effective wheel geometry must be detectable"
    assert jetson["shared"]["effective_values"]["drive.wheel_radius"] == 0.035
    assert pi["shared"]["effective_values"]["drive.wheel_radius"] == 0.034
    assert jetson["motion_relevant_sha256"] == pi["motion_relevant_sha256"], "qualification identity is pre-override"


def test_divergent_shared_calibration_values_are_detected(full_root, tmp_path):
    a = override_file(tmp_path / "a", {"frames.thermal_link.rpy": ovr_rec([0.0, 0.0, 0.01], unit="rad")})
    b = override_file(tmp_path / "b", {"frames.thermal_link.rpy": ovr_rec([0.0, 0.0, 0.02], unit="rad")})
    assert resolve(full_root, host_role="jetson", override=a).identity["shared_sha256"] != \
        resolve(full_root, host_role="pi", override=b).identity["shared_sha256"]


def test_equivalent_overrides_on_both_hosts_are_compatible(full_root, tmp_path):
    a = override_file(tmp_path / "a", {"drive.wheel_radius": ovr_rec(0.035, author="jetson-operator")})
    b = override_file(tmp_path / "b", {"drive.wheel_radius": ovr_rec(0.035, reason="same value, other record",
                                                                         expires="2027-01-10T17:00:00Z")})
    jetson = resolve(full_root, host_role="jetson", override=a).identity
    pi = resolve(full_root, host_role="pi", override=b).identity
    assert jetson["shared_sha256"] == pi["shared_sha256"]
    assert jetson["host_sha256"] != pi["host_sha256"], "override provenance is host-local"


def test_expired_override_is_excluded_from_the_shared_identity(full_root, tmp_path):
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035, expires="2027-01-10T11:00:00Z")})
    jetson = resolve(full_root, host_role="jetson", override=ovr).identity
    pi = resolve(full_root, host_role="pi").identity
    assert jetson["shared_sha256"] == pi["shared_sha256"]
    assert jetson["host"]["override"]["expired_at_launch"] == ["drive.wheel_radius"]


def test_identity_digest_is_platform_independent():
    """Pinned digest of a canonical document with floats, nesting and non-ASCII text: equal on the
    arm64 development host and the amd64 CI runner (the same test runs in both)."""
    doc = {"b": [0.1, 1e-7, 2.5, -0.0034], "a": {"z": "Ünïcode", "n": None, "t": True, "i": 3}, "c": 0.30 / 3}
    assert identity.canonical(doc) == ('{"a":{"i":3,"n":null,"t":true,"z":"Ünïcode"},"b":[0.1,1e-07,2.5,-0.0034],'
                                       '"c":0.09999999999999999}').encode("utf-8")
    assert identity.digest(doc) == hashlib.sha256(identity.canonical(doc)).hexdigest()
    assert identity.digest(doc) == PINNED_DIGEST


def test_non_motion_relevant_change_keeps_motion_identity(full_root, tmp_path):
    base = resolve(full_root).identity
    acc = accepted_file(tmp_path, {"frames.thermal_link.rpy": acc_rec([0.0, 0.0, 0.01], unit="rad", procedure="CAL-THM-01")})
    new = resolve(full_root, accepted=acc).identity
    assert new["shared_sha256"] != base["shared_sha256"]
    assert new["motion_relevant_sha256"] == base["motion_relevant_sha256"]


# ------------------------------------------------- 6/7/9 unknown keys, two owners, type/unit/range/NaN
@pytest.mark.parametrize("change, fragment", [
    ({"envelope__normal__linear": {"value": float("nan"), "unit": "m/s"}}, "finite"),
    ({"envelope__normal__linear": {"value": "fast", "unit": "m/s"}}, "finite number"),
    ({"envelope__normal__linear": {"value": 200, "unit": "mm/s"}}, "unit"),
    ({"envelope__normal__linear": {"value": -0.2, "unit": "m/s"}}, "> 0"),
    ({"envelope__normal__speed": {"value": 0.2, "unit": "m/s"}}, "unknown parameter"),
    ({"safety__lease_validity": {"value": 0.3, "unit": "s"}}, "two owners"),
    ({"envelope__normal__linear": None}, "required parameter envelope.normal.linear is missing"),
    ({"envelope__normal__linear": {"value": 0.2}}, "expected {value"),
])
def test_v2_parameter_file_errors(full_root, change, fragment):
    dump(full_root / ENVELOPES, v2_file("motion_envelopes", ENVELOPE_VALUES, **change))
    assert fragment in errors_of(full_root)


def test_unknown_top_level_key_in_v2_file(full_root):
    doc = v2_file("safety_timing", SAFETY_VALUES)
    doc["extra"] = 1
    dump(full_root / SAFETY, doc)
    assert "unknown key 'extra'" in errors_of(full_root)


def test_duplicate_yaml_key_is_an_error(full_root):
    p = full_root / SAFETY
    p.write_text(p.read_text() + "parameters: {}\n")
    assert "duplicate key 'parameters'" in errors_of(full_root)


@pytest.mark.parametrize("entries, fragment", [
    ({"drive.wheel_base": acc_rec(0.3)}, "unknown parameter"),
    ({"drive.wheel_separation": acc_rec(310, unit="mm")}, "unit"),
    ({"drive.wheel_separation": acc_rec(float("nan"))}, "finite"),
    ({"drive.wheel_separation": acc_rec(0.9)}, "plausible range"),
    ({"drive.wheel_separation": acc_rec("0.31")}, "finite number"),
    ({"drive.encoder_counts_per_wheel_rev": acc_rec(1970.0, unit="counts/rev", procedure="CAL-ENC-01", colour="x")}, "unknown fields"),
    ({"drive.motor_signs": acc_rec([1, 0], unit="1", procedure="VO-06")}, "+1 or -1"),
    ({"safety.lease_validity": acc_rec(0.3, unit="s")}, "not calibration-eligible"),
    ({"drive.wheel_separation": acc_rec(0.32, accepted_by="")}, "accepted_by must be"),
])
def test_invalid_accepted_calibration_fails_resolution(full_root, tmp_path, entries, fragment):
    assert fragment in errors_of(full_root, accepted=accepted_file(tmp_path, entries))


def test_stale_accepted_calibration_fails_resolution(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.32)}, baseline_tag="billiebot-cad-ros-baseline-v0.9.0")
    assert "stale" in errors_of(full_root, accepted=acc)


def test_illustrative_records_are_refused(full_root, repo_root, tmp_path):
    ex = repo_root / "tools/calibration/examples"
    assert "illustrative" in errors_of(full_root, accepted=ex / "accepted_calibration.example.yaml")
    local = tmp_path / "example.calibration-override.yaml"
    local.write_bytes((ex / "temporary_override.example.yaml").read_bytes())
    assert "illustrative" in errors_of(full_root, override=local)
    # the tracked example itself is refused before its content is read: it is not a local file
    assert "illustrative" not in errors_of(full_root, override=ex / "temporary_override.example.yaml")


# ------------------------------------------------------------------ 11 missing calibration
def test_missing_calibration_inhibits_functions_but_resolves(full_root, tmp_path):
    gates = resolve(full_root).identity["status"]["calibration_gates"]
    assert not gates["motion.operational"]["satisfied"]
    assert gates["motion.operational"]["missing_accepted"] == ["power.battery_divider_ratio", "power.adc_reference_voltage"]
    assert not gates["motor.closed_loop_nonzero"]["satisfied"] and not gates["estimation.imu_fusion"]["satisfied"]
    acc = accepted_file(tmp_path, {"power.battery_divider_ratio": acc_rec(5.7, unit="ratio", procedure="CAL-BATT-01"),
                                   "power.adc_reference_voltage": acc_rec(4.6, unit="V", procedure="CAL-BATT-01")})
    gates = resolve(full_root, accepted=acc).identity["status"]["calibration_gates"]
    assert gates["motion.operational"]["satisfied"] and gates["power.battery_state_calibrated"]["satisfied"]
    assert not gates["motor.closed_loop_nonzero"]["satisfied"]


def test_override_is_not_an_acceptance(full_root, tmp_path):
    ovr = override_file(tmp_path, {"power.battery_divider_ratio": ovr_rec(5.7, unit="ratio")})
    gate = resolve(full_root, override=ovr).identity["status"]["calibration_gates"]["motion.operational"]
    assert not gate["satisfied"] and "not an acceptance" in gate["note"]


def test_absent_accepted_calibration_is_explicit(full_root):
    ident = resolve(full_root).identity
    assert ident["shared"]["accepted_calibration"] == {"status": "ABSENT"}
    assert all(v["layer"] != "accepted_calibration" for v in ident["shared"]["values"].values())


# ------------------------------------------------------------------ 15/16 overrides
@pytest.mark.parametrize("pid, rec", [
    ("safety.lease_validity", ovr_rec(0.4, unit="s")),
    ("envelope.normal.linear", ovr_rec(0.3, unit="m/s")),
    ("firmware.motor_nano.auto_stop_interval", ovr_rec(1.0, unit="s")),
    ("drive.motor_signs", ovr_rec([1, -1], unit="1")),
    ("mission.duration_budget", ovr_rec(600, unit="s")),
])
def test_ineligible_overrides_are_refused(full_root, tmp_path, pid, rec):
    assert "not override-eligible" in errors_of(full_root, override=override_file(tmp_path, {pid: rec}))


@pytest.mark.parametrize("rec, fragment", [
    ({k: v for k, v in ovr_rec(0.3).items() if k != "author"}, "author"),
    ({k: v for k, v in ovr_rec(0.3).items() if k != "expires_utc"}, "expires_utc"),
    (ovr_rec(0.3, reason=""), "reason must be"),
    (ovr_rec(0.3, expires="2027-01-10T08:00:00Z"), "after created_utc"),
    (ovr_rec(0.3, created_utc="2027-01-11T08:00:00Z", expires="2027-01-12T08:00:00Z"), "future"),
])
def test_invalid_override_fails_resolution(full_root, tmp_path, rec, fragment):
    assert fragment in errors_of(full_root, override=override_file(tmp_path, {"drive.wheel_separation": rec}))


def test_override_inside_the_repository_must_be_untracked(full_root):
    tracked = override_file(full_root / "billiebot_ws", {"drive.wheel_radius": ovr_rec(0.035)}, name="override.yaml")
    assert "local and untracked" in errors_of(full_root, override=tracked)
    ignored = override_file(full_root / "billiebot_ws", {"drive.wheel_radius": ovr_rec(0.035)})
    assert resolve(full_root, override=ignored).effective["drive.wheel_radius"]["layer"] == "temporary_override"


def test_expired_override_at_launch_is_ignored_with_warning(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    ovr = override_file(tmp_path, {"drive.wheel_separation": ovr_rec(0.333, expires="2027-01-10T11:00:00Z")})
    res = resolve(full_root, accepted=acc, override=ovr)
    assert res.effective["drive.wheel_separation"]["layer"] == "accepted_calibration"
    assert any("expired" in w for w in res.warnings)
    assert res.identity["host"]["override"]["expired_at_launch"] == ["drive.wheel_separation"]
    assert not res.identity["status"]["override_active"]
    without = resolve(full_root, accepted=acc).identity
    assert res.identity["configuration_sha256"] != without["configuration_sha256"]


# ------------------------------------------------------------------ 17 expiry during operation
def test_expiry_during_operation_is_detected_without_changing_values(full_root, tmp_path):
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035, expires="2027-01-10T13:00:00Z"),
                                   "frames.thermal_link.rpy": ovr_rec([0.0, 0.0, 0.01], unit="rad",
                                                                      expires="2027-01-10T12:30:00Z")})
    res = resolve(full_root, override=ovr)
    before = copy.deepcopy((res.effective, res.identity))
    mon = OverrideExpiryMonitor(res.identity)
    t1 = NOW.replace(minute=45)
    assert [e.parameter for e in mon.expired(t1)] == ["frames.thermal_link.rpy"]
    assert not mon.motion_relevant_expired(t1), "a non-motion-relevant expiry is only flagged"
    t2 = NOW.replace(hour=13, minute=1)
    assert {e.parameter for e in mon.expired(t2)} == {"drive.wheel_radius", "frames.thermal_link.rpy"}
    assert mon.motion_relevant_expired(t2)
    assert (res.effective, res.identity) == before, "expiry detection never changes an effective value"
    assert res.effective["drive.wheel_radius"]["value"] == 0.035


# ------------------------------------------------------------------ 10 constraints
def test_constraints_on_proposed_values_are_satisfied(full_root):
    st = resolve(full_root).identity["status"]["constraints"]
    for cid in ("timing.freshness_lease_autostop", "timing.lease_renewal", "envelope.normal.wheel_limit",
                "envelope.near_dog_within_normal", "envelope.min_speed_above_firmware_target", "navigation.equals_envelope"):
        assert st[cid]["status"] == "SATISFIED", (cid, st[cid])


def test_constraints_are_not_evaluated_without_their_owner_files(bare_root):
    root = bare_root
    st = resolve(root).identity["status"]["constraints"]
    assert st["timing.freshness_lease_autostop"]["status"] == "NOT_EVALUATED"
    assert "safety.lease_validity" in st["timing.freshness_lease_autostop"]["missing"]
    assert "navigation.equals_envelope" not in st
    assert resolve(root).identity["status"]["outputs"]["nav2_overlay"].startswith("NOT_GENERATED")


@pytest.mark.parametrize("owner, change, fragment", [
    ("safety_timing", {"safety__lease_validity": {"value": 0.6, "unit": "s"}}, "timing.freshness_lease_autostop"),
    ("safety_timing", {"safety__command_freshness_limit": {"value": 0.35, "unit": "s"}}, "timing.freshness_lease_autostop"),
    ("safety_timing", {"safety__lease_renewal_period": {"value": 0.30, "unit": "s"}}, "timing.lease_renewal"),
    ("motion_envelopes", {"envelope__normal__linear": {"value": 0.30, "unit": "m/s"}}, "envelope.normal.wheel_limit"),
    ("motion_envelopes", {"envelope__manual__angular": {"value": 2.0, "unit": "rad/s"}}, "envelope.manual.wheel_limit"),
    ("motion_envelopes", {"envelope__near_dog__linear": {"value": 0.25, "unit": "m/s"}}, "near_dog_within_normal"),
    ("motion_envelopes", {"envelope__min_linear_speed": {"value": 0.005, "unit": "m/s"}}, "min_speed_above_firmware_target"),
])
def test_constraint_violations_fail_resolution(full_root, owner, change, fragment):
    rel, values = (SAFETY, SAFETY_VALUES) if owner == "safety_timing" else (ENVELOPES, ENVELOPE_VALUES)
    dump(full_root / rel, v2_file(owner, values, **change))
    assert fragment in errors_of(full_root)


@pytest.mark.parametrize("renewal, ok", [(0.05, True), (0.10, True), (0.11, False), (0.20, False), (0.30, False)])
def test_lease_renewal_is_at_most_a_third_of_validity(full_root, renewal, ok):
    """Regression of INC1-F03: AN-08 requires renewal <= validity / 3; 0.11, 0.20 s with 0.30 s were accepted."""
    dump(full_root / SAFETY, v2_file("safety_timing", SAFETY_VALUES,
                                     safety__lease_renewal_period={"value": renewal, "unit": "s"}))
    if ok:
        assert resolve(full_root).identity["status"]["constraints"]["timing.lease_renewal"]["status"] == "SATISFIED"
    else:
        assert "constraint timing.lease_renewal" in errors_of(full_root)


def test_lease_renewal_constraint_direct():
    for r, ok in ((0.05, True), (0.10, True), (0.11, False), (0.20, False), (0.30, False)):
        res = {c.cid: c for c in constraints.evaluate({"safety.lease_renewal_period": r, "safety.lease_validity": 0.30})}
        assert res["timing.lease_renewal"].status == ("SATISFIED" if ok else "VIOLATED"), r


def test_driver_period_relation_is_not_evaluated(full_root):
    st = resolve(full_root).identity["status"]["constraints"]["timing.driver_period_autostop"]
    assert st["status"] == "NOT_EVALUATED" and st["missing"] == ["driver.command_period"]


@pytest.mark.parametrize("value", [0.0, -0.1, float("nan"), float("inf")])
def test_timing_parameters_must_be_positive_and_finite(full_root, value):
    dump(full_root / SAFETY, v2_file("safety_timing", SAFETY_VALUES, safety__lease_validity={"value": value, "unit": "s"}))
    assert "safety.lease_validity" in errors_of(full_root)


def test_wheel_limit_is_independent_of_corner_scaling(full_root):
    """The normal envelope corner (0.20 m/s, 0.8 rad/s) needs 0.324 m/s at the outer wheel, above
    v_w,max = 0.25 m/s: that is resolved by curvature-preserving scaling (V2-MOB-004), not rejected."""
    v, w, b, vw = 0.20, 0.8, 0.31, 0.25
    assert v + b / 2 * w > vw
    assert resolve(full_root).identity["status"]["constraints"]["envelope.normal.wheel_limit"]["status"] == "SATISFIED"


def test_navigation_limits_equal_the_envelope(full_root):
    res = resolve(full_root)
    follow = res.nav2_overlay["controller_server"]["ros__parameters"]["FollowPath"]
    assert follow["max_vel_x"] == 0.20 and follow["max_vel_theta"] == 0.8 and follow["decel_lim_x"] == -0.5
    values = {p: r["value"] for p, r in res.effective.items()}
    tampered = copy.deepcopy(res.nav2_overlay)
    tampered["controller_server"]["ros__parameters"]["FollowPath"]["max_vel_x"] = 0.3
    assert constraints.check_navigation(tampered, values).status == constraints.VIOLATED


def test_min_target_speed_formula():
    s = constraints.min_target_speed(3, 0.034, 2000, 0.033)
    assert math.isclose(s, 3 * 2 * math.pi * 0.034 / (2000 * 0.033))


# ------------------------------------------------------------------ outputs, atomicity, protection
def test_outputs_and_overlays(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321),
                                   "frames.imu_link.rpy": acc_rec([0.0, 0.0, -1.56], unit="rad", procedure="CAL-IMU-01")})
    res = resolve(full_root, accepted=acc)
    out = write_outputs(res, tmp_path / "rt")
    names = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert names == [".billiebot-generated", "description/geometry.effective.yaml", "description_args.yaml", "effective_config.yaml",
                     "identity.json", "nav2_overlay.yaml", "ros/all_nodes.yaml", "ros/battery_monitor.yaml", "ros/config_probe.yaml",
                     "ros/motor_nano_driver.yaml"]
    bb = yaml.safe_load((out / "ros/motor_nano_driver.yaml").read_text())["motor_nano_driver"]["ros__parameters"]
    assert bb["wheel_separation"] == 0.321 and bb["configuration_identity"] == res.identity["configuration_sha256"]
    args = yaml.safe_load((out / "description_args.yaml").read_text())
    geom = yaml.safe_load((out / "description/geometry.effective.yaml").read_text())
    assert args["geometry_file"].endswith("description/geometry.effective.yaml")
    assert geom["frames"]["imu_link"]["rpy"] == [0.0, 0.0, -1.56]
    assert geom["frames"]["imu_link"]["calibration"] is None, "in-file calibration slots stay null"
    assert not list((tmp_path / "rt").glob(".effective-*")), "no temporary directories remain"


def test_nominal_resolution_has_no_description_args(full_root, tmp_path):
    out = write_outputs(resolve(full_root), tmp_path / "rt")
    assert yaml.safe_load((out / "description_args.yaml").read_text()) == {}


def test_failed_resolution_leaves_no_stale_or_partial_outputs(full_root, tmp_path):
    out_dir = tmp_path / "rt"
    _, final = resolve_and_write(ResolverInputs(full_root, now=NOW), out_dir)
    assert (final / "identity.json").exists()
    bad = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(float("nan"))})
    with pytest.raises(ResolutionError):
        resolve_and_write(ResolverInputs(full_root, accepted=bad, now=NOW), out_dir)
    assert not final.exists() and list(out_dir.iterdir()) == []


def test_outputs_never_go_inside_the_configuration_root(full_root):
    with pytest.raises(ResolutionError, match="outside the configuration root"):
        write_outputs(resolve(full_root), full_root / "runtime")


def test_resolution_never_modifies_its_inputs(full_root, tmp_path):
    files = sorted(p for p in full_root.rglob("*") if p.is_file())
    before = {p: p.read_bytes() for p in files}
    acc = accepted_file(tmp_path, {"frames.imu_link.rpy": acc_rec([0.0, 0.0, -1.56], unit="rad", procedure="CAL-IMU-01")})
    resolve_and_write(ResolverInputs(full_root, accepted=acc, now=NOW), tmp_path / "rt")
    clear_outputs(tmp_path / "rt")
    assert sorted(p for p in full_root.rglob("*") if p.is_file()) == files
    assert all(p.read_bytes() == before[p] for p in files)


def test_in_file_calibration_slot_fails_resolution(full_root):
    p = full_root / GEOM
    text = p.read_text()
    assert "calibration: {wheel_radius: null," in text
    p.write_text(text.replace("calibration: {wheel_radius: null,", "calibration: {wheel_radius: 0.0335,"))
    assert "only calibration owner" in errors_of(full_root)


def test_resolving_the_repository_keeps_the_18_protected_files_byte_identical(repo_root, tmp_path):
    """V2-CFG-003: after resolution (with a calibrated frame, so that description outputs are
    generated) every protected file is byte-identical; generated files exist only in the runtime
    directory."""
    policy = yaml.safe_load((repo_root / "tools/validation/cad_baseline_policy.yaml").read_text())
    protected = [repo_root / p for p in policy["tier1"] + policy["tier2"]]
    assert len(protected) == 18
    before = {p: p.read_bytes() for p in protected}
    acc = accepted_file(tmp_path, {"frames.imu_link.rpy": acc_rec([0.0, 0.0, -1.56], unit="rad", procedure="CAL-IMU-01")})
    out = write_outputs(resolve_configuration(ResolverInputs(repo_root, accepted=acc, now=NOW)), tmp_path / "rt")
    assert all(p.read_bytes() == before[p] for p in protected)
    assert out.is_relative_to(tmp_path) if hasattr(out, "is_relative_to") else str(out).startswith(str(tmp_path))
