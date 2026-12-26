"""Shared fixtures of the billiebot_common E1 tests.

Every test that changes an input works on a SYNTHETIC configuration root: a temporary copy of the
few repository files the resolver reads, plus synthetic V2 owner files, layers, site files and
PQRs written by the builders below. Their values are arbitrary test numbers, labelled as such;
they are not calibrations, qualifications or site data, and they are never written into the
repository.

The real configuration root (the repository checkout) is found from $BILLIEBOT_CONFIG_ROOT or
from this file's location. If neither works the tests FAIL; they are never skipped.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import shutil
from pathlib import Path

import pytest
import yaml

NOW = dt.datetime(2027, 1, 10, 12, 0, tzinfo=dt.timezone.utc)
TAG = "billiebot-cad-ros-baseline-v1.0.0"
REGISTRY = "billiebot_ws/src/billiebot_common/config/parameter_registry.yaml"
POLICY = "tools/validation/cad_baseline_policy.yaml"
GEOM = "billiebot_ws/src/billiebot_description/config/geometry.yaml"
BASE = "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
BENCH = "billiebot_ws/src/billiebot_sensor_tests/config/sensor_bench.yaml"
FIRMWARE = "firmware/motor_nano/RevB/ROSArduinoBridge/ROSArduinoBridge.ino"
MAP_YAML = "billiebot_ws/src/billiebot_navigation/maps/my_apartment_v1.yaml"
MAP_PGM = "billiebot_ws/src/billiebot_navigation/maps/my_apartment_v1.pgm"
SAFETY = "billiebot_ws/src/billiebot_safety/config/safety_timing.yaml"
ENVELOPES = "billiebot_ws/src/billiebot_safety/config/motion_envelopes.yaml"
COPIED = (REGISTRY, POLICY, GEOM, BASE, BENCH, FIRMWARE, MAP_YAML, MAP_PGM, SAFETY, ENVELOPES)
MARK = "SYNTHETIC E1 TEST FIXTURE - arbitrary values, not a calibration, qualification or site record"


def _find_repo_root() -> Path:
    env = os.environ.get("BILLIEBOT_CONFIG_ROOT")
    if env and (Path(env) / REGISTRY).is_file():
        return Path(env).resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / POLICY).is_file() and (parent / REGISTRY).is_file():
            return parent
    pytest.fail("configuration root not found: set BILLIEBOT_CONFIG_ROOT to the repository checkout "
                "(the development container mounts it at /repo)")


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return _find_repo_root()


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path: Path, doc, header: str = MARK) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {header}\n" + yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return path


# Synthetic V2 owner files: the committed provisional values, plus a synthetic navigation minimum speed, which no
# owner states (P-MOB-16). The committed values themselves are checked in test_safety_owners.py.
def _owner_values(rel: str) -> dict:
    doc = yaml.safe_load((_find_repo_root() / rel).read_text(encoding="utf-8"))
    return {pid: (rec["value"], rec["unit"]) for pid, rec in doc["parameters"].items()}


SAFETY_VALUES = _owner_values(SAFETY)
ENVELOPE_VALUES = {**_owner_values(ENVELOPES), "envelope.min_linear_speed": (0.02, "m/s")}


def unimplemented_owners(root: Path) -> Path:
    """The state before an owner exists: both files absent and their owners `planned` in the registry."""
    for rel in (SAFETY, ENVELOPES):
        (root / rel).unlink(missing_ok=True)
    doc = yaml.safe_load((root / REGISTRY).read_text(encoding="utf-8"))
    for owner in ("safety_timing", "motion_envelopes"):
        doc["owners"][owner]["status"] = "planned"
    dump(root / REGISTRY, doc)
    return root


def v2_file(owner: str, values: dict, **changes) -> dict:
    params = {pid: {"value": v, "unit": u} for pid, (v, u) in values.items()}
    for pid, rec in changes.items():
        pid = pid.replace("__", ".")
        if rec is None:
            params.pop(pid, None)
        else:
            params[pid] = rec
    return {"schema_version": 1, "owner": owner, "parameters": params}


@pytest.fixture
def root(tmp_path, repo_root) -> Path:
    """Synthetic configuration root: copies of the committed files."""
    dest = tmp_path / "root"
    for rel in COPIED:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo_root / rel, dest / rel)
    return dest


@pytest.fixture
def bare_root(root) -> Path:
    """As `root`, with the two safety owners not implemented: their parameters are not established."""
    return unimplemented_owners(root)


@pytest.fixture
def full_root(root) -> Path:
    """Synthetic configuration root with synthetic safety-timing and envelope files."""
    dump(root / SAFETY, v2_file("safety_timing", SAFETY_VALUES))
    dump(root / ENVELOPES, v2_file("motion_envelopes", ENVELOPE_VALUES))
    return root


def acc_rec(value, unit="m", procedure="CAL-ODOM-02", **kw) -> dict:
    return {"value": value, "unit": unit, "procedure": procedure, "measured_utc": "2027-01-05T10:00:00Z",
            "evidence": "synthetic-test-fixture", "accepted_by": "test", "accepted_utc": "2027-01-06T10:00:00Z", **kw}


def ovr_rec(value, unit="m", expires="2027-01-10T18:00:00Z", **kw) -> dict:
    return {"value": value, "unit": unit, "reason": "synthetic test", "author": "test",
            "created_utc": "2027-01-10T09:00:00Z", "expires_utc": expires, **kw}


def accepted_file(directory: Path, entries: dict, **top) -> Path:
    doc = {"schema_version": 1, "layer": "accepted_calibration", "illustrative": False, "baseline_tag": TAG,
           "entries": entries, **top}
    return dump(directory / "accepted.yaml", doc)


def override_file(directory: Path, entries: dict, name="local.calibration-override.yaml", **top) -> Path:
    doc = {"schema_version": 1, "layer": "temporary_override", "illustrative": False, "entries": entries, **top}
    return dump(directory / name, doc)


def site_doc(root: Path, **changes) -> dict:
    doc = {
        "schema_version": 1, "site_id": "test_site", "illustrative": False,
        "network": {"ros_domain_id": 7, "multicast": False,
                    "dds_peers": [{"host": "jetson", "address": "192.0.2.10"}, {"host": "pi", "address": "192.0.2.11"}]},
        "console": {"bind_address": "192.0.2.11", "port": 8080},
        "time_zone": "UTC",
        "maps": {"test_map": {"yaml": MAP_YAML, "yaml_sha256": sha256(root / MAP_YAML),
                              "image_sha256": sha256(root / MAP_PGM)}},
        "scan_patterns": {"turn": {"sectors": [{"from": {"value": -1.0, "unit": "rad"}, "to": {"value": 1.0, "unit": "rad"}}]}},
        "routes": {"loop": {"map_id": "test_map", "waypoints": [
            {"name": "a", "x": {"value": 0.0, "unit": "m"}, "y": {"value": 0.0, "unit": "m"},
             "yaw": {"value": 0.0, "unit": "rad"}, "permitted_stop": True},
            {"name": "b", "x": {"value": 1.0, "unit": "m"}, "y": {"value": 0.5, "unit": "m"},
             "yaw": {"value": 1.0, "unit": "rad"}, "scan_pattern": "turn"}]}},
        "report_zones": {"zone_a": {"map_id": "test_map", "label": "Zone A", "polygon": [[0, 0], [1, 0], [1, 1]]}},
        "degraded_monitoring": {"test_map": {"policy": "END_MISSION"}},
        "mission_budgets": {"duration_budget": {"value": 1800, "unit": "s"},
                            "patrol_observation_budget": {"value": 60, "unit": "s"},
                            "patrol_detection_cooldown": {"value": 120, "unit": "s"},
                            "search_observation_budget": {"value": 300, "unit": "s"},
                            "navigation_leg_budget": {"value": 120, "unit": "s"}},
        "secrets": {"file": "test_site.secrets.yaml", "keys": ["console_passphrase"]},
        "hosts": {"pi": {"console_enabled": True}, "jetson": {"console_enabled": False}},
    }
    for path, value in changes.items():
        cur = doc
        keys = path.split("__")
        for k in keys[:-1]:
            cur = cur[k]
        if value is None:
            cur.pop(keys[-1], None)
        else:
            cur[keys[-1]] = value
    return doc


def site_file(directory: Path, doc: dict) -> Path:
    return dump(directory / "site" / "test_site.yaml", doc)


def pqr_doc(**changes) -> dict:
    """A synthetic stage-v1 (MANUAL only) record whose prerequisites are mostly not stated."""
    doc = {
        "schema_version": 1, "illustrative": False,
        "identity": {"record_version": 1, "date": "2027-01-08T00:00:00Z", "accepted_by": "test",
                     "supersedes": 0, "change_summary": MARK},
        "qualification_stage": "v1",
        "firmware_applicability": {"motor_nano": {"source_commit": "abc1234", "build": "test-build"},
                                   "sensor_nano": {"source_commit": "def5678", "build": "test-build"},
                                   "match_basis": "deployment_record"},
        "motor_direction_encoder_sign": {"left": {"qualified": True}, "right": {"qualified": True},
                                         "harness_identity": "test-harness", "evidence": "synthetic"},
        "calibration_status": {"accepted_calibration_sha256": None, "override_permitted": {}},
        "startup_reset_behaviour": {"established": False, "evidence": None},
        "electrical_safety_prerequisites": {k: {"satisfied": False, "evidence": None}
                                            for k in ("isolation_method", "defined_startup_states", "independent_stop")},
        "power_system_qualification": {"battery_calibration_accepted": True, "policy_thresholds_accepted": False,
                                       "evidence": "synthetic"},
        "qualified_operating_envelope": {"speed": None, "acceleration": None},
        "environmental_restrictions": {"map_ids": [], "floor_types": [], "billie_free_in_area": False},
        "configuration_identity": {"motion_relevant_sha256": None},
        "authorized_modes": {"manual": True, "mission": False},
        "authorized_commissioning_activities": ["CA-1"],
    }
    for path, value in changes.items():
        cur = doc
        keys = path.split("__")
        for k in keys[:-1]:
            cur = cur[k]
        cur[keys[-1]] = value
    return doc


FIRMWARE_RUNNING = {"motor_nano": {"source_commit": "abc1234", "build": "test-build"},
                    "sensor_nano": {"source_commit": "def5678", "build": "test-build"}}


# ---------------------------------------------------------------- fully consistent qualification
# Synthetic stand-ins for the battery policy thresholds P-PWR-05 to -08, which belong to a later
# increment (battery_monitor) and are absent from the real registry. Added only to the COPIED
# registry of a synthetic root, so that a fully consistent record can be exercised.
POLICY_FILE = "billiebot_ws/src/billiebot_power/config/battery_policy.yaml"
POLICY_PARAMS = {"power.policy.warning_threshold": ("P-PWR-05", "V", 10.5),
                 "power.policy.critical_threshold": ("P-PWR-06", "V", 9.9),
                 "power.policy.shutdown_threshold": ("P-PWR-07", "V", 9.5),
                 "power.policy.filter_window": ("P-PWR-08", "s", 5.0)}
QUALIFIED_ACCEPTED = {
    "power.battery_divider_ratio": acc_rec(6.1, unit="ratio", procedure="CAL-BATT-01"),
    "power.adc_reference_voltage": acc_rec(5.02, unit="V", procedure="CAL-BATT-01"),
    "drive.motor_signs": acc_rec([1, -1], unit="1", procedure="VO-06"),
    "drive.encoder_signs": acc_rec([1, 1], unit="1", procedure="VO-06"),
}


def add_policy_owner(root: Path) -> None:
    reg_path = root / REGISTRY
    reg = yaml.safe_load(reg_path.read_text())
    reg["owners"]["battery_policy"] = {"file": POLICY_FILE, "format": "v2_parameter_file", "status": "planned",
                                       "description": MARK}
    for pid, (register, unit, _) in POLICY_PARAMS.items():
        reg["parameters"][pid] = {"register": register, "kind": "scalar", "unit": unit, "constraint": "positive",
                                  "required": True, "change_class": "EA", "motion_relevant": False,
                                  "calibration_eligible": False, "override_eligible": False,
                                  "nominal": {"owner": "battery_policy"}}
    reg_path.write_text(yaml.safe_dump(reg, sort_keys=False))
    dump(root / POLICY_FILE, v2_file("battery_policy", {pid: (v, u) for pid, (_, u, v) in POLICY_PARAMS.items()}))


def qualified_changes(motion_sha: str, accepted_sha: str, **changes) -> dict:
    """pqr_doc changes for a record in which every prerequisite is stated with evidence: a synthetic
    stage-v3 record (restricted operational MISSION, MANUAL kept) at a later record version."""
    ev = "synthetic-evidence"
    base = {
        "identity": {"record_version": 5, "date": "2027-01-08T00:00:00Z", "accepted_by": "test",
                     "supersedes": 4, "change_summary": MARK},
        "qualification_stage": "v3",
        "configuration_identity__motion_relevant_sha256": motion_sha,
        "calibration_status__accepted_calibration_sha256": accepted_sha,
        "startup_reset_behaviour": {"established": True, "evidence": ev},
        "electrical_safety_prerequisites": {k: {"satisfied": True, "evidence": ev}
                                            for k in ("isolation_method", "defined_startup_states", "independent_stop")},
        "power_system_qualification": {"battery_calibration_accepted": True, "policy_thresholds_accepted": True,
                                       "evidence": ev},
        "qualified_operating_envelope": {"speed": {"linear": {"value": 0.15, "unit": "m/s"},
                                                   "angular": {"value": 0.6, "unit": "rad/s"}},
                                         "acceleration": {"linear": {"value": 0.5, "unit": "m/s^2"},
                                                          "angular": {"value": 1.5, "unit": "rad/s^2"}}},
        "environmental_restrictions": {"map_ids": ["test_map"], "floor_types": ["hard"], "billie_free_in_area": False},
        "authorized_modes": {"manual": True, "mission": True},
    }
    base.update(changes)
    return base


# ------------------------------------------------------------- evidence identity (E1, INC-2B)
NO_CONFIGURATION = "NOT_APPLICABLE: this test resolves no configuration"


@pytest.fixture
def configuration_evidence(record_property):
    """Records, as the JUnit property `configuration_identity`, the configuration identity a test
    actually resolved (`role=sha;...` when it resolved several, keyed by host role), or NOT_APPLICABLE
    with the reason when it resolved none. Used by the runtime-identity test modules, whose results are
    per-SVO evidence (tools/ci/svo_report.py checks the property)."""
    found: list[tuple[str, str]] = []
    yield found
    if not found:
        record_property("configuration_identity", NO_CONFIGURATION)
        return
    if len(found) == 1:
        record_property("configuration_identity", found[0][1])
        return
    roles = [r for r, _ in found]
    count: dict[str, int] = {}
    labels = []
    for role, sha in found:
        count[role] = count.get(role, 0) + 1
        labels.append(f"{role}#{count[role]}={sha}" if roles.count(role) > 1 else f"{role}={sha}")
    record_property("configuration_identity", ";".join(labels))


def resolved(configuration_evidence: list, identity: dict) -> dict:
    """Note a resolution's identity for the test's evidence; returns it unchanged."""
    configuration_evidence.append((identity["host"]["host_role"], identity["configuration_sha256"]))
    return identity
