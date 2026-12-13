"""Synthetic, deterministic measurement sources for the Sensor Nano model.

Every value here is SYNTHETIC: it exists to exercise framing, rates, sequence and time handling and
fault modes. None is a measurement, a calibration or a plausible description of the robot; the
battery source in particular is a raw ADC count with no voltage meaning (SW §12.4: the firmware
emits counts and no conversion exists on the device).

Sources return what the firmware reads from the chips (BNO055 register values, Adafruit library
float results, analogRead counts), so that the firmware model applies the same conversions as
sensor_nano.ino.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ImuRaw:
    quat: tuple[int, int, int, int]   # QUA_DATA (w, x, y, z), int16, 2^14 per unit
    gyro: tuple[int, int, int]        # GYR_DATA, int16, 16 LSB per dps
    accel: tuple[int, int, int]       # ACC_DATA, int16, 100 LSB per m/s^2 (gravity included)
    calib: int                        # CALIB_STAT byte


@dataclass
class SyntheticSources:
    yaw_rate_rad_s: float = 0.1
    accel_raw: tuple[int, int, int] = (0, 0, 981)
    calib: int = 0xFF
    mag_raw: tuple[int, int, int] = (320, 80, -640)   # 1/16 uT
    adc_count: int = 700                              # analogRead(A0), 10-bit
    adc_steps: list[tuple[int, int]] = field(default_factory=list)  # (t_us from boot, count) changes
    pressure_pa: float = 101325.0
    temperature_c: float = 22.5
    fusion_mode: int = 12                             # OPERATION_MODE_NDOF read back by getMode()

    def imu(self, t_us: int) -> ImuRaw:
        yaw = self.yaw_rate_rad_s * t_us * 1e-6
        q = (math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
        gz = round(math.degrees(self.yaw_rate_rad_s) * 16)
        return ImuRaw(tuple(int(round(c * 16384)) for c in q), (0, 0, gz), self.accel_raw, self.calib)

    def mag(self, t_us: int) -> tuple[int, int, int]:
        return self.mag_raw

    def adc(self, t_us: int) -> int:
        v = self.adc_count
        for t, c in self.adc_steps:
            if t_us >= t:
                v = c
        return v

    def adc_sum(self, first_us: int, n: int, period_us: int) -> int:
        """Sum of analogRead() over n loop iterations at first_us + k * period_us (piecewise constant)."""
        if n <= 0:
            return 0
        bounds = sorted(t for t, _ in self.adc_steps if first_us < t <= first_us + (n - 1) * period_us)
        total, k = 0, 0
        for b in bounds + [None]:
            k_end = n if b is None else min(n, -(-(b - first_us) // period_us))
            if k_end > k:
                total += (k_end - k) * self.adc(first_us + k * period_us)
                k = k_end
        return total

    def baro(self, t_us: int) -> tuple[float, float]:
        return self.pressure_pa, self.temperature_c
