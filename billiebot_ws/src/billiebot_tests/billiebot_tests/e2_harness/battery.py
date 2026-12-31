"""Inputs of the real battery chain in E2 (#44): Sensor Nano simulator, sensor_nano_driver, battery_monitor, supervisor.

The pack voltage is a count of the simulated converter; nothing is measured. The conversion is written out here independently of the code under
test: count = V / (ratio * reference) * 1024 with the synthetic accepted constants of `POWER`.

The boundary written by `write_history` is the isolated test representation of a verified power cycle or battery service (OD-INC5-03). No
operational code can write one; on a robot there is none, and the monitor then reports that the history is not established. After a critical battery it names the
event it came after (`critical_event`), which nobody can do before that event (OD-INC5B3-01). Without a name the file has the format that 7bafce4 wrote.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

RATIO, REFERENCE = 6.0, 5.0
POWER = {"power.battery_divider_ratio": (RATIO, "ratio", "CAL-BATT-01"), "power.adc_reference_voltage": (REFERENCE, "V", "CAL-BATT-01")}
# Synthetic thresholds of the billiebot_common test fixtures: warning 10.5, critical 9.9, shutdown 9.5, margin 0.3 V (deep excursion 9.6 V).
WARNING, CRITICAL, SHUTDOWN, DEEP = 10.5, 9.9, 9.5, 9.6


def count(volts: float) -> float:
    """The mean count nearest to this pack voltage with the two decimals of a record."""
    return round(volts / (RATIO * REFERENCE) * 1024, 2)


def volts(mean: float) -> float:
    return mean / 1024 * RATIO * REFERENCE


def write_history(state_dir: Path, boundary: str = "e2-battery-service-1", warning: bool = False, critical: bool = False, resolves: str = "") -> Path:
    body = {"boundary": boundary, "critical": critical, "critical_since": None, "format": "billiebot.power_history/2", "host_start": "", "open": False,
            "shutdown": False, "warning": warning}
    if resolves:
        body.update(format="billiebot.power_history/3", resolves=resolves)
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    path = Path(state_dir) / "power_history.json"
    path.write_text(json.dumps({**body, "sha256": hashlib.sha256(text.encode()).hexdigest()}))
    return path


def critical_event(state_dir: Path) -> str:
    """The critical battery in the supervisor's record."""
    x, = (x for x in json.loads((Path(state_dir) / "safety_latches.json").read_text())["latches"] if x["code"] == "FLT-PWR-CRITICAL")
    return f"{x['code']}@{x['time_ns']}"


def level(volts_: float, signal: int, duration_s: float | None = None) -> dict:
    """The pack has this voltage from the n-th signal to the simulator on."""
    f = {"fault": "adc_level", "trigger": {"at_signal": signal}, "params": {"value": count(volts_)}}
    return f if duration_s is None else {**f, "clear": {"duration_us": round(duration_s * 1e6)}}
