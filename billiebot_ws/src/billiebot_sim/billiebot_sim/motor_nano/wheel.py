"""Synthetic deterministic wheel-response model (ID-INC2-02).

NOT a model of the JGA25-371 motors, the L298N, the battery, the floor or the robot. Its only purpose
is to close the firmware's PID loop with something deterministic so that the controller, the frame
timing, the auto-stop and the fault modes can be exercised. All parameters are synthetic and
labelled as such. Nothing about speed, torque, stopping distance, wheel slip, physical polarity or
safety may be concluded from it (SW §32.8).

Model per wheel, per millisecond: an undriven channel (reset, bootloader) or |PWM| below a synthetic
breakaway value commands zero speed; otherwise the commanded speed is proportional to
(|PWM| - breakaway). Speed follows it with a first-order lag; position integrates speed; the encoder
count is the floor of the position. `sign` = +1 is the qualified convention the PID needs (positive
PWM gives increasing firmware counts, SW §13.11 / ICP §10.9); -1 is the reversed-feedback fault.
`imposed`: the wheel turns at this speed whatever the bridge does (0: it is held); None: the model above.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Synthetic defaults. 4300 counts/s at full PWM is about 142 counts per 33 ms frame, the order of the
# labelled 130 rpm of SW §13.6; it is not a measured value.
SYNTHETIC_MAX_COUNTS_PER_S = 4300.0
SYNTHETIC_TIME_CONSTANT_S = 0.08
SYNTHETIC_BREAKAWAY_PWM = 30


@dataclass
class SyntheticWheel:
    max_counts_per_s: float = SYNTHETIC_MAX_COUNTS_PER_S
    time_constant_s: float = SYNTHETIC_TIME_CONSTANT_S
    breakaway_pwm: int = SYNTHETIC_BREAKAWAY_PWM
    sign: int = 1
    imposed: float | None = None    # [count/s]
    speed: float = 0.0        # [count/s]
    position: float = 0.0     # [count]

    def commanded_speed(self, signed_pwm: int | None) -> float:
        if signed_pwm is None or abs(signed_pwm) <= self.breakaway_pwm:
            return 0.0
        mag = (abs(signed_pwm) - self.breakaway_pwm) / (255 - self.breakaway_pwm)
        return math.copysign(min(mag, 1.0) * self.max_counts_per_s, signed_pwm)

    def step_ms(self, signed_pwm: int | None) -> int:
        """Advance 1 ms; returns the change of the encoder count."""
        dt = 0.001
        target = self.commanded_speed(signed_pwm)
        self.speed += (target - self.speed) * dt / (self.time_constant_s + dt)
        if self.imposed is not None:
            self.speed = self.imposed
        before = math.floor(self.position)
        self.position += self.sign * self.speed * dt
        return math.floor(self.position) - before
