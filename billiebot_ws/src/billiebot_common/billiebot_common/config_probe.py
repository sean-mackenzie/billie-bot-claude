"""config_probe: a harmless demonstration node for launch-time resolution (INC-1, E1 only).

It touches no device and publishes nothing. It reads the parameters it was given (nominal file,
then the resolver's overlays), logs the configuration identity it loaded and, if `report_file` is
set, writes them as JSON. Then it exits.
"""

from __future__ import annotations

import json
import sys

import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter


def main(argv: list[str] | None = None) -> int:
    rclpy.init(args=argv)
    node = Node("config_probe", automatically_declare_parameters_from_overrides=True)
    try:
        def get(name: str):
            if not node.has_parameter(name):
                return None
            p = node.get_parameter(name)
            return None if p.type_ == Parameter.Type.NOT_SET else p.value

        report = {k: get(k) for k in ("configuration_identity", "configuration_motion_identity",
                                      "configuration_override_active", "wheel_radius", "wheel_separation")}
        node.get_logger().info(f"loaded configuration identity {report['configuration_identity']}")
        target = get("report_file")
        if target:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(report, fh, sort_keys=True)
        return 0 if report["configuration_identity"] not in (None, "unresolved") else 1
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())
