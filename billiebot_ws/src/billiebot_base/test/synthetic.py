"""Synthetic resolver inputs for driver tests (INC3-P03): run-local, through the resolver's normal interface.

The file builders are those of billiebot_common's E1 tests, loaded from their source file. Nothing here is a
calibration or a qualification. The positive control is a version-0, stage-v0 record that states both wheels'
direction evidence and authorizes NO mode and NO commissioning activity: the driver-side prerequisites are
met while the snapshot carries no physical authorization, so a MOCK process may load it.
Used by billiebot_base/test and, loaded from this file, by billiebot_tests/e2.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import os
import shutil
from pathlib import Path

import yaml

NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def repo_root() -> Path:
    env = os.environ.get("BILLIEBOT_CONFIG_ROOT")
    for p in ([Path(env)] if env else []) + list(Path(__file__).resolve().parents):
        if (p / "billiebot_ws/src/billiebot_common/config/parameter_registry.yaml").is_file():
            return p
    raise RuntimeError("repository root not found (set BILLIEBOT_CONFIG_ROOT)")


def _builders():
    path = repo_root() / "billiebot_ws/src/billiebot_common/test/conftest.py"
    spec = importlib.util.spec_from_file_location("billiebot_common_test_builders", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bc = _builders()
FIRMWARE = bc.FIRMWARE_RUNNING


def stamp(delta_h: float) -> str:
    return (NOW + dt.timedelta(hours=delta_h)).strftime("%Y-%m-%dT%H:%M:%SZ")


def config_root(dest: Path, *, planned: bool = True, safety: dict | None = None, envelopes: dict | None = None,
                policy: dict | None = None) -> Path:
    """A copy of the files the resolver reads; planned: with synthetic safety-timing and
    envelope owners, otherwise with neither owner implemented. policy: a complete synthetic battery policy, with these changes."""
    for rel in bc.COPIED:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo_root() / rel, dest / rel)
    if planned:
        bc.dump(dest / bc.SAFETY, bc.v2_file("safety_timing", {**bc.SAFETY_VALUES, **(safety or {})}))
        bc.dump(dest / bc.ENVELOPES, bc.v2_file("motion_envelopes", {**bc.ENVELOPE_VALUES, **(envelopes or {})}))
    else:
        bc.unimplemented_owners(dest)
    if policy is not None:
        bc.add_policy_owner(dest, **policy)
    return dest


def accepted(directory: Path, motor=(1, 1), encoder=(1, 1), imu: bool = False, signs: bool = True,
             extra: dict | None = None) -> Path:
    """extra: {parameter: (value, unit, procedure)} further synthetic accepted values."""
    def rec(value, unit, procedure):
        return bc.acc_rec(value, unit=unit, procedure=procedure, measured_utc=stamp(-48), accepted_utc=stamp(-24))
    entries = {}
    if signs:
        entries["drive.motor_signs"] = rec(list(motor), "1", "VO-06")
        entries["drive.encoder_signs"] = rec(list(encoder), "1", "VO-06")
    if imu:
        entries["frames.imu_link.rpy"] = rec([0.0, 0.0, -1.5707963], "rad", "CAL-IMU-01")
    for pid, (value, unit, procedure) in (extra or {}).items():
        entries[pid] = rec(value, unit, procedure)
    return bc.accepted_file(directory, entries)


def envelope(linear=0.20, angular=0.80, linear_acceleration=0.5, angular_acceleration=1.5) -> dict:
    """Synthetic numeric limits of a record; by default those configured for NORMAL."""
    return {"speed": {"linear": {"value": linear, "unit": "m/s"}, "angular": {"value": angular, "unit": "rad/s"}},
            "acceleration": {"linear": {"value": linear_acceleration, "unit": "m/s^2"},
                             "angular": {"value": angular_acceleration, "unit": "rad/s^2"}}}


def signs_in(accepted_path: Path) -> list[tuple[int, int]]:
    """(motor, encoder) sign per wheel of an accepted file; +1 where it states none."""
    e = yaml.safe_load(accepted_path.read_text())["entries"]
    m, c = (e.get(f"drive.{k}_signs", {"value": [1, 1]})["value"] for k in ("motor", "encoder"))
    return list(zip(m, c))


def direction_record(directory: Path, motion_sha: str, accepted_path: Path, history: bool = True, **changes) -> Path:
    """The positive-control qualification record (see the module docstring), with its synthetic acceptance history."""
    left, right = signs_in(accepted_path)
    base = dict(
        identity={"record_version": 0, "date": stamp(-12), "accepted_by": "test", "supersedes": None,
                  "change_summary": bc.MARK},
        qualification_stage="v0",
        configuration_identity__motion_relevant_sha256=motion_sha,
        calibration_status__accepted_calibration_sha256=hashlib.sha256(accepted_path.read_bytes()).hexdigest(),
        motor_direction_encoder_sign={"left": bc.wheel(motor=left[0], encoder=left[1]), "right": bc.wheel(motor=right[0], encoder=right[1]),
                                      "harness_identity": bc.HARNESS, "evidence": "synthetic"},
        qualified_operating_envelope=envelope(),
        authorized_modes={"manual": False, "mission": False},
        authorized_commissioning_activities=[])
    base.update(changes)
    return bc.pqr_file(directory / "pqr.yaml", bc.pqr_doc(**base), True if history else None)


def mode_record(directory: Path, motion_sha: str, accepted_path: Path, **changes) -> Path:
    """A synthetic stage-v3 record in which every record-level prerequisite of both modes is stated. A nonphysical process refuses to run under it."""
    left, right = signs_in(accepted_path)
    base = bc.qualified_changes(motion_sha, hashlib.sha256(accepted_path.read_bytes()).hexdigest(), motor_direction_encoder_sign={
        "left": bc.wheel(motor=left[0], encoder=left[1]), "right": bc.wheel(motor=right[0], encoder=right[1]), "harness_identity": bc.HARNESS, "evidence": bc.MARK})
    return bc.pqr_file(directory / "pqr.yaml", bc.pqr_doc(**{**base, "authorized_commissioning_activities": [], **changes}))


def firmware_record(directory: Path, **devices) -> Path:
    """A synthetic firmware deployment record in the resolver's input format."""
    doc = {**{d: devices.get(d, FIRMWARE[d]) for d in ("motor_nano", "sensor_nano")}, "hardware": devices.get("hardware", dict(bc.HARDWARE_RUNNING))}
    p = directory / "firmware_identity.yaml"
    p.write_text(f"# {bc.MARK}\n" + yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    return p


def override(directory: Path, hours: float, parameter="drive.wheel_radius", value=0.0345, unit="m") -> Path:
    return bc.override_file(directory, {parameter: bc.ovr_rec(value, unit=unit, expires=stamp(hours), created_utc=stamp(-1))})
