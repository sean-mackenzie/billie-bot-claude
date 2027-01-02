"""What supervisor and arbiter take from the verified snapshot (SW §26). No ROS parameters repeat a value here, so
none can differ from the snapshot. A value that is not established is never replaced by a default: it blocks."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from billiebot_base import driver_config as dc
from billiebot_base.authorization import ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, Envelope
from billiebot_common.config import strict_yaml

from . import eligibility

HOLD = "power.policy.shutdown_hold_time"
GATE = "motion.operational"                          # accepted power calibration (V2-PWR-003, -013)
TIMING = {"command_freshness": "safety.command_freshness_limit", "renewal": "safety.lease_renewal_period",
          "validity": "safety.lease_validity", "heartbeat": "safety.heartbeat_timeout",
          **{f"{k}_age": f"safety.freshness.{k}" for k in (
              "base_status", "sensor_status", "power_status", "power_measurement", "mission_status", "node_status", "scan",
              "dog_state", "estimator", "pi_link")},
          "publisher_period": "safety.publisher_check_period", "stop_confirmation": "safety.stop_confirmation_time",
          "still_cpf": "safety.no_motion.measured", "uncommanded_cpf": "safety.uncommanded.measured",
          "clock_offset": "timing.clock_offset_bound"}
SPACE = {"near_dog_radius": "envelope.near_dog.radius", "hold_enter": "proximity_hold.enter_distance",
         "hold_release": "proximity_hold.release_distance", "hold_release_time": "proximity_hold.release_time",
         "pose_age": "localization.max_pose_age", "sigma_xy": "localization.max_sigma_xy", "sigma_yaw": "localization.max_sigma_yaw"}
MOTION = {"wheel_radius": "drive.wheel_radius", "wheel_separation": "drive.wheel_separation", "wheel_max": "motion.wheel_speed_limit",
          "acceleration": "envelope.acceleration.linear", "angular_acceleration": "envelope.acceleration.angular"}


class NotEstablished(dc.ConfigurationInvalid):
    pass


def values(snap: Mapping[str, Any], names: Mapping[str, str]) -> dict[str, float]:
    out, missing = {}, []
    for name, pid in names.items():
        rec, value = snap["shared"]["values"].get(pid), snap["shared"]["effective_values"].get(pid)
        if rec is None or rec["status"] != "ESTABLISHED" or value is None:
            missing.append(pid)
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or not (math.isfinite(value) and value > 0):
            raise dc.ConfigurationInvalid(f"{pid}: expected a finite value > 0")
        else:
            out[name] = float(value)
    if missing:
        raise NotEstablished(f"not established in the configuration: {', '.join(missing)}")
    return out


def envelopes(snap: Mapping[str, Any], qualified: Envelope | None) -> dict[int, Envelope]:
    """Configured limits, none above the qualified one."""
    m = values(snap, MOTION)
    out = {}
    for eid, key in ((ENV_NORMAL, "normal"), (ENV_NEAR_DOG, "near_dog"), (ENV_MANUAL, "manual")):
        v = values(snap, {"v": f"envelope.{key}.linear", "w": f"envelope.{key}.angular"})
        out[eid] = dc.clamp(Envelope(eid, v["v"], v["w"], m["wheel_max"], m["acceleration"], m["angular_acceleration"]), qualified)
    return out


def footprint(snap: Mapping[str, Any], geometry_file: Path) -> tuple[tuple[float, float], ...]:
    """The CAD footprint from its protected owner file, which must be the one the snapshot was resolved from."""
    data = Path(geometry_file).read_bytes()
    expected = snap["shared"]["nominal_sources"]["geometry"]["sha256"]
    if hashlib.sha256(data).hexdigest() != expected:
        raise dc.ConfigurationInvalid(f"{geometry_file} is not the geometry the configuration was resolved from")
    doc = strict_yaml.load(Path(geometry_file))
    found = [v["footprint"] for v in (doc, *doc.values()) if isinstance(v, dict) and "footprint" in v]
    points = tuple((float(x), float(y)) for x, y in found[0]) if len(found) == 1 else ()
    if len(points) < 3 or not all(math.isfinite(c) for p in points for c in p):
        raise dc.ConfigurationInvalid("no usable footprint polygon in the geometry file")
    return points


@dataclass(frozen=True)
class SafetyConfiguration:
    configuration_sha: str
    shared_sha: str
    motion_sha: str
    data_source: str
    timing: Mapping[str, float]
    space: Mapping[str, float]
    envelopes: Mapping[int, Envelope]
    footprint: tuple[tuple[float, float], ...]
    eligibility: eligibility.Eligibility
    power_calibration: tuple[str, ...]               # why power calibration is not accepted; empty: it is
    override_expires: float | None                   # [epoch s]
    qualification: Mapping[str, Any]
    power_hold: float | None = None                  # [s] longest time in the critical battery state before the shutdown; None: the policy is not resolved


def load(snap: Mapping[str, Any], data_source: str, geometry_file: Path) -> SafetyConfiguration:
    e = eligibility.evaluate(snap, data_source)
    t, s = values(snap, TIMING), values(snap, SPACE)
    if not (t["command_freshness"] < t["validity"] and t["renewal"] <= t["validity"] / 3 + 1e-9):
        raise dc.ConfigurationInvalid("time-out order violated (AN-08): freshness < validity, renewal <= validity / 3")
    gate = snap["status"]["calibration_gates"].get(GATE) or {}
    missing = () if gate.get("satisfied") is True else tuple(gate.get("missing_accepted") or ("gate missing from the snapshot",))
    return SafetyConfiguration(
        snap["configuration_sha256"], snap["shared_sha256"], snap["motion_relevant_sha256"], data_source, t, s,
        envelopes(snap, e.limits), footprint(snap, geometry_file), e, missing, dc.override_expiry(snap["host"]),
        snap["status"]["qualification"],
        values(snap, {"hold": HOLD})["hold"] if (snap["status"].get("battery_policy") or {}).get("state") == "SATISFIED" else None)
