"""Encoder samples and wheel odometry (SW §13.9, §16.5 AN-05; V2-MOB-012, -013). No ROS, no clock.

`EncoderTracker` decides, for each `e` reply, whether the change since the last trusted sample may be
integrated. Nothing is ever integrated across a sample it rejects, and nothing is invented:

  BASELINE     the first sample; the first consistent one after a rejection; the first after a gap longer
               than MAX_INTEGRATION_GAP_S: counts are only taken as the new reference (a later-than-first
               baseline loses the motion since the last trusted sample and is a latched discontinuity)
  ACCEPTED     change since the last trusted sample is plausible for the actual interval: integrate
  REJECTED     impossible change (torn read, corrupted reply) or invalid time. The next sample is never
               integrated either: it becomes a BASELINE when it is consistent with the last trusted sample
               (the rejected one was wrong) or with the rejected one (the count really is there now, or the
               reference was torn), and is rejected otherwise. Rejections count as consecutive until a
               sample is ACCEPTED
  AMBIGUOUS    the reply may belong to an earlier request (unsequenced protocol, after a time-out): not
               used as a measurement; the reference is kept
  UNAVAILABLE  no wheel-speed limit is established, so plausibility cannot be judged: not integrated
  RESET        both counts back near zero: the Motor Nano restarted

Reset rule. Counts restart at zero. It is recognized when both new counts are within NEAR_ZERO of zero
and the previous ones were at least LARGE (a change that would need about 1.4 m/s within one 33 ms cycle), or,
after a missing reply, when both are within AFTER_GAP_ZERO of zero and the previous were at least
NEAR_ZERO. A reset while the counts are still small cannot be told from motion by the counts; a real reset
also silences the device for its boot time, which ends in the communication fault first.

`Odometry` integrates accepted wheel travel with the midpoint rule and the AN-05 covariance. The
coefficients are PROVISIONAL placeholders, conservative on purpose (AN-05 (b)), not measurements:

  K_SLIP = 0.05 m^1/2     five times the 0.01 illustrated in AN-05: 50 mm of wheel-travel sigma per metre
                          (P-MOB-17 is TBD by characterization on the home's floors, SC-04)
  SIGMA_T = 20 ms/sqrt(12) = 5.8 ms   the sample was taken somewhere between the request and the reply, at most one
                          reply deadline (P-MOB-08) apart: standard deviation of a uniform error of that width
  quantization            sigma_q = count size / sqrt(6), the difference of two uniform errors (AN-05); also the
                          uncertainty of the start pose, so that no diagonal element is ever zero

Systematic errors (r, n, b, unequal wheels) are not covered by any covariance (AN-05 limitations).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import diff_drive as dd

BASELINE, ACCEPTED, REJECTED, AMBIGUOUS, UNAVAILABLE, RESET = (
    "BASELINE", "ACCEPTED", "REJECTED", "AMBIGUOUS", "UNAVAILABLE", "RESET")
NEAR_ZERO, LARGE, AFTER_GAP_ZERO = 50, 500, 3    # [count]
MAX_INTEGRATION_GAP_S = 0.25
PLAUSIBILITY_MARGIN = 3.0                        # k of SW §13.9
K_SLIP = 0.05                                    # [m^1/2] P-MOB-17 placeholder
SIGMA_T_S = 0.020 / math.sqrt(12.0)              # [s]


@dataclass(frozen=True)
class Sample:
    kind: str
    t: float                                     # sample time given by the caller (monotonic) [s]
    raw: tuple[int, int]                         # firmware counts (left, right) as received
    delta: tuple[int, int] = (0, 0)              # accepted change, wheel frame (encoder sign applied)
    dt: float = math.nan
    reason: str = ""


class EncoderTracker:
    def __init__(self, r: float, n: float, wheel_max: float | None, encoder_signs: tuple[int, int]):
        if tuple(abs(s) for s in encoder_signs) != (1, 1):
            raise ValueError("encoder signs must be +1 or -1")
        self.r, self.n, self.wheel_max, self.signs = r, n, wheel_max, encoder_signs
        self._raw: tuple[int, int] | None = None
        self._t = math.nan
        self._suspect: tuple[tuple[int, int], float] | None = None  # the last rejected sample
        self.rejected = 0
        self.consecutive_rejected = 0
        self.resets = 0
        self.discontinuity_latched = False       # odometry lost motion it cannot recover

    def _reset_seen(self, raw: tuple[int, int], after_gap: bool) -> bool:
        assert self._raw is not None
        new, old = max(map(abs, raw)), max(map(abs, self._raw))
        return (new <= NEAR_ZERO and old >= LARGE) or (after_gap and new <= AFTER_GAP_ZERO and old >= NEAR_ZERO)

    def _baseline(self, raw: tuple[int, int], t: float) -> None:
        self._raw, self._t, self._suspect = raw, t, None

    def _plausible(self, raw: tuple[int, int], since: tuple[int, int], dt: float) -> bool:
        return max(abs(dd.delta32(raw[i], since[i])) for i in (0, 1)) <= dd.plausible_delta(
            self.wheel_max, self.r, self.n, dt, PLAUSIBILITY_MARGIN)

    def update(self, raw: tuple[int, int], t: float, *, after_gap: bool = False, ambiguous: bool = False) -> Sample:
        """Classify one reply. after_gap: a reply is missing since the previous sample."""
        if not math.isfinite(t):
            return self._reject(raw, t, math.nan, "sample time is not finite")
        if self._raw is None:
            if ambiguous:
                return Sample(AMBIGUOUS, t, raw, reason="reply may belong to an earlier request")
            self._baseline(raw, t)
            return Sample(BASELINE, t, raw, reason="first sample")
        if self._reset_seen(raw, after_gap):
            self.resets += 1
            self.discontinuity_latched = True
            self._baseline(raw, t)
            return Sample(RESET, t, raw, reason="both encoder counts returned to near zero")
        if ambiguous:
            return Sample(AMBIGUOUS, t, raw, reason="reply may belong to an earlier request")
        dt = t - self._t
        if dt <= 0.0:
            return self._reject(raw, t, dt, "sample time did not advance")
        if self.wheel_max is None:
            self._baseline(raw, t)
            return Sample(UNAVAILABLE, t, raw, dt=dt, reason="no wheel-speed limit established: plausibility unknown")
        d = (dd.delta32(raw[0], self._raw[0]), dd.delta32(raw[1], self._raw[1]))
        plausible = self._plausible(raw, self._raw, dt)
        if self._suspect is not None:
            s_raw, s_t = self._suspect
            if plausible or (t > s_t and self._plausible(raw, s_raw, t - s_t)):
                self.discontinuity_latched = True
                self._baseline(raw, t)
                return Sample(BASELINE, t, raw, dt=dt, reason="new reference after a rejected sample: motion since "
                                                              "the last trusted sample is not integrated")
        if not plausible:
            return self._reject(raw, t, dt, f"implausible change {d[0]} {d[1]} in {dt * 1000:.0f} ms")
        if dt > MAX_INTEGRATION_GAP_S:
            self.discontinuity_latched = True
            self._baseline(raw, t)
            return Sample(BASELINE, t, raw, dt=dt, reason=f"gap of {dt:.2f} s: motion in it is not integrated")
        self._baseline(raw, t)
        self.consecutive_rejected = 0
        return Sample(ACCEPTED, t, raw, (self.signs[0] * d[0], self.signs[1] * d[1]), dt)

    def _reject(self, raw: tuple[int, int], t: float, dt: float, why: str) -> Sample:
        if math.isfinite(t):
            self._suspect = (raw, t)
        self.rejected += 1
        self.consecutive_rejected += 1
        return Sample(REJECTED, t, raw, dt=dt, reason=why)


@dataclass(frozen=True)
class OdometrySample:
    t: float
    x: float
    y: float
    theta: float                                 # wrapped to (-pi, pi]
    v: float
    w: float
    pose_covariance: tuple[tuple[float, float, float], ...]  # (x, y, theta)
    var_v: float
    var_w: float
    joint_position: tuple[float, float]          # [rad] accumulated wheel angle
    joint_velocity: tuple[float, float]          # [rad/s]


class Odometry:
    def __init__(self, r: float, n: float, b: float, k_slip: float = K_SLIP, sigma_t: float = SIGMA_T_S):
        self.r, self.n, self.b, self.k_slip, self.sigma_t = r, n, b, k_slip, sigma_t
        self.count = dd.count_size(r, n)
        self.x = self.y = self.theta = 0.0
        self.counts = [0, 0]
        # The start pose defines the odom frame; it is known to the resolution of a count, not exactly.
        start = (self.count ** 2 / 6.0, self.count ** 2 / 6.0, 2.0 * (self.count / b) ** 2 / 6.0)
        self.p = [[start[i] if i == j else 0.0 for j in range(3)] for i in range(3)]

    def wheel_variance(self, ds: float) -> float:
        return self.k_slip ** 2 * abs(ds) + self.count ** 2 / 6.0

    def integrate(self, sample: Sample) -> OdometrySample:
        if sample.kind != ACCEPTED:
            raise ValueError(f"a {sample.kind} sample is never integrated")
        dt, b = sample.dt, self.b
        ds_l, ds_r = sample.delta[0] * self.count, sample.delta[1] * self.count
        ds, dth = 0.5 * (ds_r + ds_l), (ds_r - ds_l) / b
        mid = self.theta + 0.5 * dth
        c, s = math.cos(mid), math.sin(mid)
        self.x += ds * c
        self.y += ds * s
        self.theta = math.remainder(self.theta + dth, 2.0 * math.pi)
        for i in (0, 1):
            self.counts[i] += sample.delta[i]
        var_l, var_r = self.wheel_variance(ds_l), self.wheel_variance(ds_r)
        # P <- F P F' + G diag(var_l, var_r) G' of the midpoint update
        f = ((1.0, 0.0, -ds * s), (0.0, 1.0, ds * c), (0.0, 0.0, 1.0))
        h = 0.5 * ds / b
        g = ((0.5 * c + h * s, 0.5 * c - h * s), (0.5 * s - h * c, 0.5 * s + h * c), (-1.0 / b, 1.0 / b))
        fp = [[sum(f[i][k] * self.p[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        q = (var_l, var_r)
        self.p = [[sum(fp[i][k] * f[j][k] for k in range(3)) + sum(g[i][k] * q[k] * g[j][k] for k in range(2))
                   for j in range(3)] for i in range(3)]
        v, w = ds / dt, dth / dt
        spread = (var_r + var_l) / dt ** 2
        rad = 2.0 * math.pi / self.n
        return OdometrySample(
            sample.t, self.x, self.y, self.theta, v, w, tuple(tuple(row) for row in self.p),
            spread / 4.0 + (v * self.sigma_t / dt) ** 2, spread / b ** 2 + (w * self.sigma_t / dt) ** 2,
            (self.counts[0] * rad, self.counts[1] * rad), (sample.delta[0] * rad / dt, sample.delta[1] * rad / dt))
