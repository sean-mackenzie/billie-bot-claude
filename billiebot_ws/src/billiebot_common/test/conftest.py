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
BRIDGE = "billiebot_ws/src/billiebot_base/billiebot_base/base_bridge.py"
BENCH = "billiebot_ws/src/billiebot_sensor_tests/config/sensor_bench.yaml"
FIRMWARE = "firmware/motor_nano/RevB/ROSArduinoBridge/ROSArduinoBridge.ino"
MAP_YAML = "billiebot_ws/src/billiebot_navigation/maps/my_apartment_v1.yaml"
MAP_PGM = "billiebot_ws/src/billiebot_navigation/maps/my_apartment_v1.pgm"
SAFETY = "billiebot_ws/src/billiebot_safety/config/safety_timing.yaml"
ENVELOPES = "billiebot_ws/src/billiebot_safety/config/motion_envelopes.yaml"
COPIED = (REGISTRY, POLICY, GEOM, BASE, BRIDGE, BENCH, FIRMWARE, MAP_YAML, MAP_PGM)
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


# Synthetic V2 owner files with the SW §26.7 proposed values (provisional, not qualified).
SAFETY_VALUES = {"safety.command_freshness_limit": (0.25, "s"), "safety.lease_renewal_period": (0.10, "s"),
                 "safety.lease_validity": (0.30, "s")}
ENVELOPE_VALUES = {"motion.wheel_speed_limit": (0.25, "m/s"),
                   "envelope.normal.linear": (0.20, "m/s"), "envelope.normal.angular": (0.8, "rad/s"),
                   "envelope.near_dog.linear": (0.10, "m/s"), "envelope.near_dog.angular": (0.5, "rad/s"),
                   "envelope.manual.linear": (0.15, "m/s"), "envelope.manual.angular": (0.6, "rad/s"),
                   "envelope.acceleration.linear": (0.5, "m/s^2"), "envelope.acceleration.angular": (1.5, "rad/s^2"),
                   "envelope.min_linear_speed": (0.02, "m/s")}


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
    """Synthetic configuration root without the planned V2 owner files."""
    dest = tmp_path / "root"
    for rel in COPIED:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo_root / rel, dest / rel)
    return dest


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
    doc = {
        "schema_version": 1, "illustrative": False,
        "identity": {"record_version": 1, "date": "2027-01-08T00:00:00Z", "accepted_by": "test",
                     "supersedes": 0, "change_summary": MARK},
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
