"""What the Nano drivers take from the resolved configuration, and nothing else (SW §26.4; V2-CFG-003, -004).

The launch resolves the configuration and gives the node the effective directory, the configuration
identity, the complete-snapshot identity and the node's generated overlay. Here the snapshot is verified
with the common library (collector.load_snapshot: digests, launch identity, firmware and qualification
status), each overlay value the node received is compared with the snapshot, and the values are checked for
type, finiteness and sign. The values used are the snapshot's.

Two outcomes are kept apart:
  * ConfigurationInvalid   the snapshot, an identity, an overlay value or a required value is wrong. The
                           driver never opens its port.
  * a valid configuration with something absent (safety timing or envelopes not established yet, no accepted
    signs, no applicable physical qualification record). The driver runs, inhibited; `motion_blocks` lists
    every reason.

`motion_blocks` is the driver's own, permanent condition for a non-zero target (V2-MOB-016): accepted
motor and encoder signs in effect; a valid PQR recording the direction and encoder-sign qualification of
both wheels (which the record schema ties to VO-06 evidence and a harness identity); and that record
matching the running firmware, the motion-relevant configuration and the accepted calibration record. It
is not the operational-mode approval: which mode is authorized is the supervisor's decision, carried by
the lease, and the full refusal matrix is INC-5.

Sign consistency. The RevB PID compares its target with its own encoder count: both are in the firmware's
frame. In steady state the raw count of a wheel therefore moves in the direction of the argument sent, and
the measured wheel motion is encoder_sign * motor_sign * target. An accepted pair whose product is -1
describes a wheel that would run opposite to the command while the odometry says so; no host sign can
repair that (it is a wiring or pairing condition), so it blocks motion as inconsistent evidence.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from billiebot_common.config import pqr, strict_yaml
from billiebot_common.runtime_identity.collector import DATA_SOURCES, NON_PHYSICAL_ENV, IdentityError, load_snapshot

from .authorization import ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, Envelope

#: ROS parameter of motor_nano_driver -> registry parameter (parameter_registry.yaml `ros_parameters`;
#: test_driver_config checks that the two agree).
MOTOR_PARAMETERS = {
    "wheel_radius": "drive.wheel_radius",
    "wheel_separation": "drive.wheel_separation",
    "encoder_counts_per_wheel_rev": "drive.encoder_counts_per_wheel_rev",
    "motor_signs": "drive.motor_signs",
    "encoder_signs": "drive.encoder_signs",
    "firmware_pid_interval": "firmware.motor_nano.pid_interval",
    "firmware_auto_stop_interval": "firmware.motor_nano.auto_stop_interval",
    "firmware_min_effective_target": "firmware.motor_nano.min_effective_target",
    "command_freshness_limit": "safety.command_freshness_limit",
    "lease_validity": "safety.lease_validity",
    "wheel_speed_limit": "motion.wheel_speed_limit",
    "envelope_normal_linear": "envelope.normal.linear",
    "envelope_normal_angular": "envelope.normal.angular",
    "envelope_near_dog_linear": "envelope.near_dog.linear",
    "envelope_near_dog_angular": "envelope.near_dog.angular",
    "envelope_manual_linear": "envelope.manual.linear",
    "envelope_manual_angular": "envelope.manual.angular",
    "envelope_acceleration_linear": "envelope.acceleration.linear",
    "envelope_acceleration_angular": "envelope.acceleration.angular",
    "wheel_step_factor": "motion.wheel_step_factor",
    "tracking_excess_ratio": "safety.tracking.excess_ratio",
    "tracking_excess_margin": "safety.tracking.excess_margin",
    "tracking_time": "safety.tracking.time",
    "no_motion_target": "safety.no_motion.target",
    "no_motion_measured": "safety.no_motion.measured",
    "no_motion_time": "safety.no_motion.time",
    "uncommanded_measured": "safety.uncommanded.measured",
    "uncommanded_time": "safety.uncommanded.time",
}
MONITOR = ("tracking_excess_ratio", "tracking_excess_margin", "tracking_time", "no_motion_target", "no_motion_measured",
           "no_motion_time", "uncommanded_measured", "uncommanded_time")
SIGNS = ("motor_signs", "encoder_signs")
#: Without these the driver cannot interpret its own encoders: their absence is an invalid configuration.
REQUIRED = ("wheel_radius", "wheel_separation", "encoder_counts_per_wheel_rev", "motor_signs", "encoder_signs",
            "firmware_pid_interval", "firmware_auto_stop_interval", "firmware_min_effective_target")
SIGN_GATE = "motor.closed_loop_nonzero"
PQR_PREREQUISITES = (("motor_direction_encoder_sign", "direction and encoder-sign qualification (VO-06)"),
                     ("internal_negative_feedback", "internal negative feedback of both channels (VO-06)"),
                     ("wheel_signs", "wheel signs in effect"),
                     ("owner_acceptance", "owner acceptance"),
                     ("hardware_applicability", "harness and DD-01 arrangement"),
                     ("firmware_applicability", "firmware applicability"),
                     ("configuration_identity", "motion-relevant configuration identity"),
                     ("accepted_calibration_record", "accepted-calibration record"),
                     ("qualified_operating_envelope", "qualified operating envelope"))
FRAME_FIELDS = ("odom_frame", "base_frame", "left_joint_name", "right_joint_name")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_/]{0,63}$")
FLT_CFG = "FLT-CFG"


class ConfigurationInvalid(ValueError):
    pass


@dataclass(frozen=True)
class SnapshotIdentity:
    configuration: str
    motion: str
    snapshot: str
    firmware: str = ""                       # established identity of this driver's device; empty: not established


@dataclass(frozen=True)
class MonitorLimits:
    """Motion-consistency limits per wheel (P-SAF-04, P-MOB-18), in counts per PID frame and seconds."""
    tracking_excess_ratio: float = 0.5
    tracking_excess_margin: float = 6.0
    tracking_time: float = 0.3
    no_motion_target: float = 6.0
    no_motion_measured: float = 1.0
    no_motion_time: float = 1.0
    uncommanded_measured: float = 3.0
    uncommanded_time: float = 0.3


def clamp(envelope: Envelope, *limits: Envelope | None) -> Envelope:
    """`envelope` with every limit no larger than in any of `limits`: the smaller of configured and qualified."""
    known = [x.limits() for x in limits if x is not None]
    return Envelope(envelope.envelope_id, *(min(v) for v in zip(envelope.limits(), *known)))


def qualified_limits(qualification: Mapping[str, Any]) -> Envelope | None:
    """The numeric limits of the physical qualification record, None when it states none. It has no wheel-speed limit."""
    q = qualification.get("qualified_envelope")
    return None if q is None else Envelope(0, q["linear"], q["angular"], math.inf, q["linear_acceleration"], q["angular_acceleration"])


@dataclass(frozen=True)
class MotorConfiguration:
    identity: SnapshotIdentity
    r: float
    b: float
    n: float
    tf: float
    auto_stop: float
    min_effective: float
    motor_signs: tuple[int, int]
    encoder_signs: tuple[int, int]
    freshness: float | None
    lease_validity: float | None
    envelopes: Mapping[int, Envelope]        # configured limits per envelope id; empty when not established
    wheel_max: float | None
    layers: Mapping[str, str | None]         # provenance layer of every value, for the log
    motion_blocks: tuple[str, ...]
    override_expires: float | None = None    # earliest expiry of an active motion-relevant override [epoch s]
    step_factor: float = 2.0                 # P-MOB-15
    monitor: MonitorLimits | None = MonitorLimits()      # None: not established

    def limits_for(self, lease: Envelope) -> Envelope:
        """The lease's envelope, never above the configured and qualified one."""
        if lease.envelope_id not in self.envelopes:
            return Envelope(lease.envelope_id, 0.0, 0.0, 0.0, 0.0, 0.0)
        return clamp(lease, self.envelopes[lease.envelope_id])


@dataclass(frozen=True)
class FrameNames:
    odom_frame: str
    base_frame: str
    left_joint_name: str
    right_joint_name: str


def frame_names(values: Mapping[str, Any]) -> FrameNames:
    bad = [k for k in FRAME_FIELDS if not isinstance(values.get(k), str) or not NAME_RE.match(values[k])]
    if bad:
        raise ConfigurationInvalid(f"frame or joint names missing or invalid: {bad}")
    return FrameNames(*(values[k] for k in FRAME_FIELDS))


def protected_frame_names(base_driver_yaml: Path) -> dict[str, str]:
    """The four frame and joint names from their protected owner file (Tier 2, node key `base_bridge`).
    Only the names are read: r and b come from the resolver, and a retired driver setting that reappears in
    the file is an error, not a value."""
    doc = strict_yaml.load(Path(base_driver_yaml))
    try:
        p = doc["base_bridge"]["ros__parameters"]
    except (KeyError, TypeError):
        raise ConfigurationInvalid("base_driver.yaml: node key base_bridge missing") from None
    extra = sorted(set(p) - set(FRAME_FIELDS) - {"wheel_radius", "wheel_separation"})
    if extra:
        raise ConfigurationInvalid(f"base_driver.yaml holds retired driver settings {extra} (OD-INC3-01)")
    frame_names(p)
    return {k: p[k] for k in FRAME_FIELDS}


# ------------------------------------------------------------------------------------ snapshot
def verified_snapshot(effective_dir: str, configuration_identity: str, snapshot_identity: str,
                      data_source: str, env: Mapping[str, str]) -> dict[str, Any]:
    if data_source not in DATA_SOURCES:
        raise ConfigurationInvalid(f"data_source must be given explicitly as one of {DATA_SOURCES}")
    if data_source == "PHYSICAL" and env.get(NON_PHYSICAL_ENV):
        raise ConfigurationInvalid(f"data source PHYSICAL refused under the non-physical execution contract ({NON_PHYSICAL_ENV})")
    if not effective_dir:
        raise ConfigurationInvalid("no effective_dir: the node was not started from a resolution")
    try:
        snap = load_snapshot(Path(effective_dir), configuration_identity or None, snapshot_identity or None)
    except IdentityError as exc:
        raise ConfigurationInvalid(str(exc)) from None
    q = snap["status"]["qualification"]
    if data_source != "PHYSICAL" and (q["manual_authorized"] or q["mission_authorized"] or q["authorized_activities"]):
        raise ConfigurationInvalid(f"a {data_source} process cannot run under a snapshot that carries physical "
                                   "operational authorization")
    return snap


def snapshot_identity(snap: Mapping[str, Any], snapshot: str, device: str, data_source: str) -> SnapshotIdentity:
    rec = (snap["status"].get("firmware_identity_record") or {}).get(device) if data_source == "PHYSICAL" else None
    fw = f"source_commit={rec['source_commit']};build={rec['build']}" if rec else ""
    return SnapshotIdentity(snap["configuration_sha256"], snap["motion_relevant_sha256"], snapshot, fw)


def _value(name: str, value: Any) -> Any:
    """Checked value: a finite positive float, or a pair of signs."""
    if name in SIGNS:
        v = list(value) if isinstance(value, (list, tuple)) or hasattr(value, "tolist") else None
        if v is None or len(v) != 2 or any(isinstance(x, bool) or not isinstance(x, int) or x not in (1, -1) for x in v):
            raise ConfigurationInvalid(f"{name}: expected two signs (+1 or -1) in left, right order")
        return (int(v[0]), int(v[1]))
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ConfigurationInvalid(f"{name}: expected a finite value > 0")
    return float(value)


def _motion_blocks(status: Mapping[str, Any], motor: tuple[int, int], encoder: tuple[int, int],
                   not_established: list[str]) -> tuple[str, ...]:
    out = []
    if not_established:
        out.append(f"not established in the configuration: {', '.join(not_established)}")
    gate = (status.get("calibration_gates") or {}).get(SIGN_GATE)
    if not isinstance(gate, dict) or gate.get("satisfied") is not True:
        missing = (gate or {}).get("missing_accepted", "gate missing from the snapshot")
        out.append(f"no accepted motor and encoder signs in effect ({SIGN_GATE}: {missing})")
    q = status["qualification"]
    if q["record_status"] != pqr.RECORD_VALID:
        out.append(f"no valid physical qualification record ({q['record_status']})")
    else:
        for key, what in PQR_PREREQUISITES:
            st = ((q.get("prerequisites") or {}).get(key) or {}).get("status")
            if st != pqr.SATISFIED:
                out.append(f"physical qualification record: {what} {st or 'missing'}")
    for i, side in enumerate(("left", "right")):
        if motor[i] * encoder[i] != 1:
            out.append(f"inconsistent sign record for the {side} wheel: motor sign {motor[i]:+d}, encoder sign "
                       f"{encoder[i]:+d} (the firmware loop tracks its own count, so they must be equal)")
    return tuple(out)


def override_expiry(host: Mapping[str, Any]) -> float | None:
    active = (host.get("override") or {}).get("active") or {}
    times = [dt.datetime.fromisoformat(o["expires_utc"]).timestamp() for o in active.values() if o.get("motion_relevant")]
    return min(times) if times else None


def load_motor_configuration(effective_dir: str, configuration_identity: str, snapshot_id: str, data_source: str,
                             overlay: Mapping[str, Any], env: Mapping[str, str]) -> MotorConfiguration:
    """overlay: the ROS parameters the node actually received, by name; a name that was not set is absent."""
    snap = verified_snapshot(effective_dir, configuration_identity, snapshot_id, data_source, env)
    shared = snap["shared"]
    values, layers, missing = {}, {}, []
    active = ((snap["host"].get("override") or {}).get("active") or {})
    for name, pid in MOTOR_PARAMETERS.items():
        rec = shared["values"].get(pid)
        if rec is None:
            raise ConfigurationInvalid(f"{pid}: not part of the resolved snapshot")
        effective = shared["effective_values"].get(pid)
        if rec["status"] != "ESTABLISHED" or effective is None:
            if name in overlay:
                raise ConfigurationInvalid(f"{name}: the node received a value for {pid}, which the snapshot does not establish")
            if name in REQUIRED:
                raise ConfigurationInvalid(f"{pid}: required value not established (no private default)")
            missing.append(pid)
            continue
        values[name] = _value(name, effective)
        layers[pid] = "temporary_override" if pid in active else rec["layer"]
        if name not in overlay:
            raise ConfigurationInvalid(f"{name}: the node did not receive the effective value of {pid}")
        if _value(name, overlay[name]) != values[name]:
            raise ConfigurationInvalid(f"{name}: the node's parameter differs from the resolved value of {pid}")
    unknown = sorted(set(overlay) - set(MOTOR_PARAMETERS))
    if unknown:
        raise ConfigurationInvalid(f"unknown driver parameters {unknown}")
    fresh, valid, stop = values.get("command_freshness_limit"), values.get("lease_validity"), values["firmware_auto_stop_interval"]
    if fresh is not None and valid is not None and not fresh < valid < stop:
        raise ConfigurationInvalid("time-out order violated: command freshness < lease validity < firmware auto-stop (AN-08)")
    envelopes = {}
    accel = (values.get("envelope_acceleration_linear"), values.get("envelope_acceleration_angular"))
    wheel = values.get("wheel_speed_limit")
    for eid, key in ((ENV_NORMAL, "normal"), (ENV_NEAR_DOG, "near_dog"), (ENV_MANUAL, "manual")):
        lin, ang = values.get(f"envelope_{key}_linear"), values.get(f"envelope_{key}_angular")
        if None not in (lin, ang, wheel, *accel):
            envelopes[eid] = clamp(Envelope(eid, lin, ang, wheel, *accel), qualified_limits(snap["status"]["qualification"]))
    motor, encoder = values["motor_signs"], values["encoder_signs"]
    return MotorConfiguration(
        snapshot_identity(snap, snapshot_id, "motor_nano", data_source), values["wheel_radius"], values["wheel_separation"],
        values["encoder_counts_per_wheel_rev"], values["firmware_pid_interval"], stop, values["firmware_min_effective_target"],
        motor, encoder, fresh, valid, envelopes, wheel, layers, _motion_blocks(snap["status"], motor, encoder, missing),
        override_expiry(snap["host"]), values.get("wheel_step_factor", 2.0),
        MonitorLimits(**{k: values[k] for k in MONITOR}) if all(k in values for k in MONITOR) else None)
