"""Cross-parameter constraints checked by the resolver (SW §26.4; V2-NAV-016, V2-MOB-019).

Each constraint is evaluated on the effective values. When a participating parameter is not
established (its owner file does not exist yet), the constraint is reported NOT_EVALUATED with the
missing parameters; it is never reported as satisfied.

The per-wheel speed limit v_w,max (P-MOB-10) is an independent parameter. The constraint here is
that each envelope limit is reachable on its own: straight-line speed v <= v_w,max and in-place
rotation (b/2)·ω <= v_w,max. A combined (v, ω) corner above the wheel limit is NOT an error: such
commands are scaled by one factor that preserves curvature (AN-03, V2-MOB-004), which is the
arbiter's and driver's behaviour, not a configuration rule.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

SATISFIED, VIOLATED, NOT_EVALUATED = "SATISFIED", "VIOLATED", "NOT_EVALUATED"
ENVELOPES = ("normal", "near_dog", "manual")


@dataclass
class ConstraintResult:
    cid: str
    status: str
    detail: str
    requirement: str
    missing: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        d = {"status": self.status, "detail": self.detail, "requirement": self.requirement}
        if self.missing:
            d["missing"] = self.missing
        return d


def _check(cid: str, requirement: str, needs: list[str], values: dict[str, Any],
           test: Callable[..., tuple[bool, str]]) -> ConstraintResult:
    missing = [p for p in needs if values.get(p) is None]
    if missing:
        return ConstraintResult(cid, NOT_EVALUATED, "participating parameters not established", requirement, missing)
    ok, detail = test(*[values[p] for p in needs])
    return ConstraintResult(cid, SATISFIED if ok else VIOLATED, detail, requirement)


def _at_most(a: float, b: float) -> bool:
    """a <= b, with equality decided to floating-point tolerance (0.10 <= 0.30 / 3 holds)."""
    return a <= b or math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def min_target_speed(min_counts_per_frame: float, wheel_radius: float, counts_per_rev: float, frame_period: float) -> float:
    """Wheel rim speed [m/s] of the firmware's minimum effective target (P-MOB-16)."""
    return min_counts_per_frame * 2.0 * math.pi * wheel_radius / (counts_per_rev * frame_period)


def evaluate(values: dict[str, Any]) -> list[ConstraintResult]:
    """`values`: effective value per parameter id, None when not established."""
    out: list[ConstraintResult] = []
    out.append(_check(
        "timing.freshness_lease_autostop", "AN-08; V2-MOB-010; V2-SAF-004",
        ["safety.command_freshness_limit", "safety.lease_validity", "firmware.motor_nano.auto_stop_interval"],
        values, lambda f, l, a: (f < l < a, f"command freshness {f} s < lease validity {l} s < firmware auto-stop {a} s")))
    out.append(_check(
        "timing.lease_renewal", "AN-08; V2-SAF-004",
        ["safety.lease_renewal_period", "safety.lease_validity"],
        values, lambda r, l: (_at_most(r, l / 3.0), f"lease renewal period {r} s <= lease validity / 3 = {l / 3.0:.6g} s")))
    # AN-08 also states "driver command period << firmware auto-stop". The driver period is not a
    # registry parameter yet (motor_nano_driver, later increment) and AN-08 gives the relation only
    # qualitatively, with no numeric criterion. It is reported as not evaluated, never as satisfied.
    out.append(ConstraintResult(
        "timing.driver_period_autostop", NOT_EVALUATED,
        "qualitative relation (driver command period << firmware auto-stop); the driver command period is not "
        "a registry parameter yet and AN-08 defines no numeric criterion", "AN-08",
        ["driver.command_period"]))
    for env in ENVELOPES:
        out.append(_check(
            f"envelope.{env}.wheel_limit", "AN-03; V2-MOB-019",
            [f"envelope.{env}.linear", f"envelope.{env}.angular", "motion.wheel_speed_limit", "drive.wheel_separation"],
            values, lambda v, w, vw, b: (v <= vw and (b / 2.0) * w <= vw,
                                         f"v {v} m/s <= v_w,max {vw} m/s and (b/2)·ω = {b / 2.0 * w:.4f} m/s <= v_w,max "
                                         "(combined corners are scaled, V2-MOB-004)")))
    out.append(_check(
        "envelope.near_dog_within_normal", "SW §26.4; V2-SAF-016",
        ["envelope.near_dog.linear", "envelope.near_dog.angular", "envelope.normal.linear", "envelope.normal.angular"],
        values, lambda nv, nw, v, w: (nv <= v and nw <= w, f"near-dog ({nv}, {nw}) <= normal ({v}, {w})")))
    out.append(_check(
        "envelope.near_dog_within_manual", "OD-INC4-03",
        ["envelope.near_dog.linear", "envelope.near_dog.angular", "envelope.manual.linear", "envelope.manual.angular"],
        values, lambda nv, nw, v, w: (nv <= v and nw <= w, f"near-dog ({nv}, {nw}) <= manual ({v}, {w})")))
    out.append(_check(
        "proximity_hold.distances", "SW §22.6; P-NAV-06; P-MOB-12",
        ["proximity_hold.enter_distance", "proximity_hold.release_distance", "envelope.near_dog.radius"],
        values, lambda e, r, n: (e < r < n, f"hold {e} m < release {r} m < near-dog radius {n} m")))
    out.append(_check(
        "timing.power_measurement_within_status", "SW §15.5; V2-SAF-015",
        ["safety.freshness.power_measurement", "safety.freshness.power_status"],
        values, lambda m, t: (_at_most(m, t), f"power measurement age limit {m} s <= power status limit {t} s")))
    out += battery(values)
    out.append(_check(
        "motion.no_motion_target_effective", "P-MOB-16; P-MOB-18",
        ["safety.no_motion.target", "safety.no_motion.measured", "firmware.motor_nano.min_effective_target"],
        values, lambda t, m, e: (t > e and t > m, f"no-motion target {t} > minimum effective target {e} and measured bound {m}")))
    out.append(_check(
        "envelope.min_speed_above_firmware_target", "SW §26.4; P-MOB-16",
        ["envelope.min_linear_speed", "firmware.motor_nano.min_effective_target", "drive.wheel_radius",
         "drive.encoder_counts_per_wheel_rev", "firmware.motor_nano.pid_interval"],
        values, lambda s, m, r, n, p: (s > min_target_speed(m, r, n, p),
                                       f"minimum speed {s} m/s > firmware minimum target {min_target_speed(m, r, n, p):.5f} m/s")))
    for budget in ("mission.patrol_observation_budget", "mission.search_observation_budget",
                   "mission.navigation_leg_budget", "mission.patrol_detection_cooldown"):
        out.append(_check(
            f"budget.{budget.split('.', 1)[1]}_within_duration", "SW §26.4; V2-CFG-010",
            [budget, "mission.duration_budget"],
            values, lambda b, d, name=budget: (b <= d, f"{name} {b} s <= mission duration budget {d} s")))
    return out


CELLS = 3                                            # series cells of the pack (HW §6; AN-07: 3 x V_cell,min)
BATTERY_RATE_HZ = 5.0                                # nominal rate of the `B` record (IF-ROS-11)
THRESHOLDS = ("power.policy.warning_threshold", "power.policy.critical_threshold", "power.policy.shutdown_threshold")
AN07 = tuple(f"power.derivation.{n}" for n in ("converter_minimum", "distribution_drop", "load_sag", "cell_minimum", "stop_margin", "warning_reserve"))
#: What the policy needs a value for; without all of them it is unresolved (monitoring only), which is not an error.
POLICY_NEEDS = (*THRESHOLDS, "power.policy.shutdown_hold_time", "power.policy.deep_excursion_margin", *AN07)


def an07_critical(conv: float, dist: float, sag: float, cell: float, stop: float, u: float) -> float:
    """Lower bound of the critical threshold (AN-07 item 2) [V]."""
    return max(conv + dist + sag, CELLS * cell) + u + stop


def battery(values: dict[str, Any]) -> list[ConstraintResult]:
    """Battery plausibility, filter, timing and the AN-07 relations."""
    conv, dist, sag, cell, stop, reserve = AN07
    warn, crit, shut = THRESHOLDS
    lo, hi, u = "power.plausible.minimum", "power.plausible.maximum", "power.uncertainty.characterized"
    return [
        _check("power.plausible_range", "SW §15.5; P-PWR-04", [lo, hi], values, lambda a, b: (a < b, f"plausible range {a} V < {b} V")),
        _check("power.uncertainty_order", "AN-06", [u, "power.uncertainty.uncharacterized"], values,
               lambda a, b: (a <= b, f"uncertainty characterized in place {a} V <= not characterized {b} V")),
        _check("power.filter_window_records", "P-PWR-08", ["power.policy.filter_window", "power.policy.filter_records"], values,
               lambda w, n: (math.isclose(w * BATTERY_RATE_HZ, n, abs_tol=1e-9), f"{n} records at {BATTERY_RATE_HZ:g} Hz fill the {w} s window")),
        _check("power.persistence_order", "P-PWR-08", [f"power.policy.{n}" for n in ("deep_excursion_time", "critical_persistence", "warning_persistence")],
               values, lambda d, c, w: (d <= c <= w, f"deep excursion {d} s <= critical {c} s <= warning {w} s")),
        _check("power.validity_response", "P-PWR-09; SW §15.5",
               ["safety.freshness.power_measurement", "safety.lease_renewal_period", "safety.lease_validity", "power.validity_response_bound"],
               values, lambda m, e, l, b: (_at_most(m + e + l, b), f"measurement age {m} s + evaluation {e} s + lease validity {l} s <= {b} s")),
        _check("power.threshold_order", "AN-07; V2-PWR-007", [lo, shut, crit, warn, hi], values,
               lambda a, s, c, w, b: (a < s < c < w < b, f"{a} < shutdown {s} < critical {c} < warning {w} < {b} V")),
        _check("power.deep_excursion_level", "AN-07 item 5; P-PWR-08", [lo, crit, "power.policy.deep_excursion_margin"], values,
               lambda a, c, m: (a < c - m, f"deep-excursion level {c - m:.4g} V lies above the plausible minimum {a} V")),
        _check("power.an07_critical", "AN-07; V2-PWR-007", [crit, conv, dist, sag, cell, stop, u], values,
               lambda c, *x: (_at_most(an07_critical(*x), c), f"critical {c} V >= {an07_critical(*x):.4g} V (AN-07)")),
        _check("power.an07_warning", "AN-07; V2-PWR-007", [warn, crit, reserve], values,
               lambda w, c, r: (_at_most(c + r, w), f"warning {w} V >= critical {c} V + reserve {r} V")),
        _check("power.an07_shutdown", "AN-07; V2-PWR-007", [shut, conv, dist, sag], values,
               lambda s, a, b, c: (_at_most(a + b + c, s), f"shutdown {s} V >= converter bound {a + b + c:.4g} V"))]


# Navigation limits generated from the normal envelope (V2-NAV-016): parameter -> (envelope id, sign).
NAV2_LIMITS = {
    "max_vel_x": ("envelope.normal.linear", 1.0),
    "max_speed_xy": ("envelope.normal.linear", 1.0),
    "max_vel_theta": ("envelope.normal.angular", 1.0),
    "acc_lim_x": ("envelope.acceleration.linear", 1.0),
    "acc_lim_theta": ("envelope.acceleration.angular", 1.0),
    "decel_lim_x": ("envelope.acceleration.linear", -1.0),
    "decel_lim_theta": ("envelope.acceleration.angular", -1.0),
}
NAV2_REQUIRED = sorted({p for p, _ in NAV2_LIMITS.values()})


def nav2_overlay(values: dict[str, Any]) -> dict[str, Any] | None:
    """The generated Nav2 overlay, or None when the envelope is not established."""
    if any(values.get(p) is None for p in NAV2_REQUIRED):
        return None
    follow = {name: sign * float(values[pid]) for name, (pid, sign) in NAV2_LIMITS.items()}
    if values.get("envelope.min_linear_speed") is not None:
        follow["min_speed_xy"] = float(values["envelope.min_linear_speed"])
    return {"controller_server": {"ros__parameters": {"FollowPath": follow}}}


def check_navigation(overlay: dict[str, Any], values: dict[str, Any]) -> ConstraintResult:
    """Navigation limits must equal the envelope (and so never exceed it)."""
    follow = overlay.get("controller_server", {}).get("ros__parameters", {}).get("FollowPath", {})
    bad = []
    for name, (pid, sign) in NAV2_LIMITS.items():
        expected = sign * float(values[pid])
        if name not in follow or not math.isclose(float(follow[name]), expected, rel_tol=0.0, abs_tol=1e-12):
            bad.append(f"{name}={follow.get(name)!r} (envelope {expected})")
    if bad:
        return ConstraintResult("navigation.equals_envelope", VIOLATED, "; ".join(bad), "V2-NAV-016")
    return ConstraintResult("navigation.equals_envelope", SATISFIED, "generated limits equal the normal envelope", "V2-NAV-016")
