"""What the two Nano driver nodes share: IF-ROS-23, version text, and the start-up parameters."""

from __future__ import annotations

import time
import uuid
from importlib import metadata

from rclpy.node import Node

from billiebot_common.qos import Q_LATCHED
from billiebot_common.runtime_identity import build_info
from billiebot_interfaces.msg import DataSource, NodeStatus

#: Given by the launch (motor_nano_driver.launch.py, sensor_nano_driver.launch.py); there is no default
#: data source, port or endpoint.
IDENTITY_PARAMETERS = ("effective_dir", "configuration_identity", "snapshot_identity", "data_source", "port", "endpoint_dir", "host_id")
STATUS_PERIOD_S = 1.0


def software_version(package: str = "billiebot_base") -> str:
    """Package version and, when the build recorded it, the commit it was built from."""
    try:
        version = metadata.version(package.replace("_", "-"))
    except metadata.PackageNotFoundError:
        version = "unknown"
    stamp = build_info.load()
    commit = ((stamp or {}).get("repository_commit") or {}).get("value", "")
    return f"{package} {version}+{commit}" if commit else f"{package} {version} (build commit not established)"


def monotonic_to_ros(node: Node, t: float):
    """ROS time of a monotonic instant, by the offset of the two clocks now."""
    return (node.get_clock().now().nanoseconds + round((t - time.monotonic()) * 1e9))


class NodeStatusPublisher:
    """/system/node_status at 1 Hz and on change (Q-LATCHED). Only the executor thread uses it."""

    def __init__(self, node: Node, data_source: str, host: str = "", version: str = ""):
        self.node = node
        self.publisher = node.create_publisher(NodeStatus, "/system/node_status", Q_LATCHED)
        self.message = NodeStatus()
        self.message.node_name = node.get_name()
        self.message.data_source.value = getattr(DataSource, data_source, DataSource.UNKNOWN)
        self.message.software_version = version or software_version()
        self.message.host = host                     # empty: not given; the supervisor then accepts no evidence of this node
        self.instance_id = self.message.instance_id = uuid.uuid4().hex
        self._last, self._t = None, -1e9

    def configuration(self, configuration: str, motion: str) -> None:
        self.message.configuration_loaded = True
        self.message.configuration_identity = configuration
        self.message.motion_configuration_identity = motion

    def update(self, state: int, reasons, key=None) -> None:
        """key: what counts as a change (default: state and reasons; give one when a reason holds a number)."""
        now, key = time.monotonic(), (state, key if key is not None else tuple(reasons))
        if key == self._last and now - self._t < STATUS_PERIOD_S:
            return
        self._last, self._t = key, now
        self.message.header.stamp = self.node.get_clock().now().to_msg()
        self.message.state, self.message.reasons = state, list(reasons)
        self.publisher.publish(self.message)
