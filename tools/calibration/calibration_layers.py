#!/usr/bin/env python3
"""Compatibility command for the calibration layer library (EBR corrective action T07).

The library and the parameter registry moved into the ROS package `billiebot_common` in INC-1
(billiebot_ws/src/billiebot_common/billiebot_common/config/calibration_layers.py and
billiebot_ws/src/billiebot_common/config/parameter_registry.yaml), which is their single source.
This file keeps the original command line and import name working from a repository checkout,
without ROS:

    python tools/calibration/calibration_layers.py check-ownership
    python tools/calibration/calibration_layers.py validate FILE [FILE ...]
    python tools/calibration/calibration_layers.py resolve [--accepted FILE] [--override FILE]

The launch-time resolver (effective configuration, ROS overlays, identity) is
`ros2 run billiebot_common resolve_config` or `python -m billiebot_common.config.resolver`.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "billiebot_ws" / "src" / "billiebot_common"))

from billiebot_common.config.calibration_layers import *  # noqa: E402,F401,F403
from billiebot_common.config.calibration_layers import main as _main  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    return _main(argv, default_root=REPO_ROOT)


if __name__ == "__main__":
    sys.exit(main())
