"""E1: the battery policy owner and its AN-07 checks (INC-5; V2-CFG-002, V2-PWR-007, -013; OD-INC5-02). Synthetic numbers."""

import math

import pytest
import yaml

from billiebot_common.config import constraints, pqr
from billiebot_common.config.resolver import ResolutionError, ResolverInputs, resolve_configuration
from conftest import NOW, POWER, REGISTRY, acc_rec, accepted_file, add_policy_owner, dump, override_file, ovr_rec

pytestmark = pytest.mark.usefixtures("recorded_resolutions")

ESTABLISHED = {"power.plausible.minimum": (7.5, "V", "P-PWR-04", "RQ"), "power.plausible.maximum": (13.2, "V", "P-PWR-04", "RQ"),
               "power.uncertainty.characterized": (0.15, "V", "AN-06", "RQ"), "power.uncertainty.uncharacterized": (0.5, "V", "AN-06", "RQ"),
               "power.policy.filter_window": (5.0, "s", "P-PWR-08", "RQ"), "power.policy.filter_records": (25, "1", "P-PWR-08", "RQ"),
               "power.policy.warning_persistence": (10.0, "s", "P-PWR-08", "RQ"), "power.policy.critical_persistence": (5.0, "s", "P-PWR-08", "RQ"),
               "power.policy.deep_excursion_time": (1.0, "s", "P-PWR-08", "RQ"), "power.validity_response_bound": (1.4, "s", "P-PWR-09", "EA")}
UNRESOLVED = {"power.plausible.maximum_step", "power.plausible.step_persistence", "power.frozen_detection_time", *constraints.POLICY_NEEDS}


def resolve(root, **kw):
    return resolve_configuration(ResolverInputs(root, now=NOW, use_default_paths=False, **kw))


def errors(root, **kw):
    with pytest.raises(ResolutionError) as e:
        resolve(root, **kw)
    return "\n".join(e.value.errors)


def test_the_committed_policy_states_no_threshold(repo_root):
    r = resolve(repo_root)
    owned = {p for p, s in yaml.safe_load((repo_root / REGISTRY).read_text())["parameters"].items() if s["nominal"].get("owner") == "power_policy"}
    assert owned == set(ESTABLISHED) | UNRESOLVED
    for pid, (value, unit, row, cls) in ESTABLISHED.items():
        e = r.effective[pid]
        assert (e["value"], e["unit"], e["register"], e["change_class"], e["layer"]) == (value, unit, row, cls, "nominal"), pid
    assert all(r.effective[p]["status"] == "NOT_ESTABLISHED" and r.effective[p]["value"] is None for p in UNRESOLVED)
    st = r.identity["status"]
    assert st["battery_policy"]["state"] == pqr.NOT_ESTABLISHED and "AN-07" in st["battery_policy"]["reason"]
    assert {c for c, v in st["constraints"].items() if v["status"] == constraints.NOT_EVALUATED and c.startswith("power.")} == {
        "power.threshold_order", "power.deep_excursion_level", "power.an07_critical", "power.an07_warning", "power.an07_shutdown"}


def test_the_monitor_receives_the_effective_conversion_constants(root, tmp_path):
    p = resolve(root).ros_overlays["battery_monitor"]["battery_monitor"]["ros__parameters"]
    assert (p["battery_divider_ratio"], p["adc_reference_voltage"]) == (6.0, 5.0)
    acc = accepted_file(tmp_path, {"power.battery_divider_ratio": acc_rec(5.7, unit="ratio", procedure="CAL-BATT-01")})
    ovr = override_file(tmp_path, {"power.adc_reference_voltage": ovr_rec(4.6, unit="V")})
    r = resolve(root, accepted=acc, override=ovr)
    p = r.ros_overlays["battery_monitor"]["battery_monitor"]["ros__parameters"]
    assert (p["battery_divider_ratio"], p["adc_reference_voltage"]) == (5.7, 4.6)
    assert r.identity["status"]["calibration_gates"]["motion.operational"]["missing_accepted"] == ["power.adc_reference_voltage"]


def test_a_complete_derivation_is_resolved_and_traceable(root):
    add_policy_owner(root)
    r = resolve(root)
    assert r.identity["status"]["battery_policy"] == {"state": pqr.SATISFIED, "reason": ""}
    assert all(r.effective[p]["source"]["provenance"] for p in constraints.POLICY_NEEDS)
    assert all(v["status"] == constraints.SATISFIED for c, v in r.identity["status"]["constraints"].items() if c.startswith("power."))


@pytest.mark.parametrize("missing", constraints.POLICY_NEEDS)
def test_a_missing_policy_input_is_unresolved_not_invalid(root, missing):
    add_policy_owner(root, **{missing.replace(".", "__"): None})
    st = resolve(root).identity["status"]["battery_policy"]
    assert st["state"] == pqr.NOT_ESTABLISHED and missing in st["reason"]


def test_numbers_without_evidence_do_not_establish_a_policy(root):
    add_policy_owner(root, basis=None)
    st = resolve(root).identity["status"]["battery_policy"]
    assert st["state"] == pqr.NOT_ESTABLISHED and "no evidence stated" in st["reason"]


@pytest.mark.parametrize("change, constraint", [
    (dict(power__policy__critical_threshold=(10.5, "V")), "power.threshold_order"),
    (dict(power__policy__shutdown_threshold=(9.9, "V")), "power.threshold_order"),
    (dict(power__policy__warning_threshold=(13.3, "V")), "power.threshold_order"),
    (dict(power__policy__shutdown_threshold=(7.4, "V")), "power.threshold_order"),
    (dict(power__policy__critical_threshold=(9.55, "V")), "power.an07_critical"),
    (dict(power__derivation__cell_minimum=(3.3, "V")), "power.an07_critical"),
    (dict(power__policy__warning_threshold=(10.3, "V")), "power.an07_warning"),
    (dict(power__policy__shutdown_threshold=(9.39, "V")), "power.an07_shutdown"),
    (dict(power__policy__deep_excursion_margin=(2.4, "V")), "power.deep_excursion_level"),
    (dict(power__plausible__minimum=(13.2, "V")), "power.plausible_range"),
    (dict(power__uncertainty__characterized=(0.6, "V")), "power.uncertainty_order"),
    (dict(power__policy__filter_records=(24, "1")), "power.filter_window_records"),
    (dict(power__policy__critical_persistence=(10.1, "s")), "power.persistence_order"),
    (dict(power__validity_response_bound=(1.39, "s")), "power.validity_response")])
def test_an_inconsistent_policy_is_invalid(root, change, constraint):
    add_policy_owner(root, **change)
    assert f"constraint {constraint}:" in errors(root)


@pytest.mark.parametrize("rec, message", [
    ({"value": math.nan, "unit": "V"}, "finite"), ({"value": math.inf, "unit": "V"}, "finite"), ({"value": -1.0, "unit": "V"}, ""),
    ({"value": "10.5", "unit": "V"}, ""), ({"value": True, "unit": "V"}, ""), ({"value": 10.5, "unit": "mV"}, "unit"), ({"value": 10.5}, "expected"),
    ({"value": 10.5, "unit": "V", "basis": " "}, "basis"), ({"value": 10.5, "unit": "V", "accepted_by": "x"}, "expected"), (10.5, "expected")])
def test_a_malformed_threshold_fails_the_resolution(root, rec, message):
    doc = yaml.safe_load((root / POWER).read_text())
    doc["parameters"]["power.policy.warning_threshold"] = rec
    dump(root / POWER, doc)
    e = errors(root)
    assert "power.policy.warning_threshold" in e and message in e


@pytest.mark.parametrize("pid", ["power.policy.warning_threshold", "power.policy.filter_window", "power.plausible.minimum", "power.validity_response_bound"])
def test_no_other_layer_sets_a_policy_value(root, tmp_path, pid):
    unit = "s" if pid.endswith(("window", "bound")) else "V"
    assert pid in errors(root, override=override_file(tmp_path, {pid: ovr_rec(10.0, unit=unit)}))
    assert pid in errors(root, accepted=accepted_file(tmp_path, {pid: acc_rec(10.0, unit=unit)}))


@pytest.mark.parametrize("pid", sorted(ESTABLISHED))
def test_an_established_policy_value_has_no_private_default(root, pid):
    doc = yaml.safe_load((root / POWER).read_text())
    del doc["parameters"][pid]
    dump(root / POWER, doc)
    assert f"required parameter {pid} is missing" in errors(root)


def test_a_threshold_change_breaks_the_qualified_configuration(root):
    add_policy_owner(root)
    a = resolve(root).identity["motion_relevant_sha256"]
    add_policy_owner(root, power__policy__warning_threshold=(10.6, "V"))
    assert resolve(root).identity["motion_relevant_sha256"] != a
