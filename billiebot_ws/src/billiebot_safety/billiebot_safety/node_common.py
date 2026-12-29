"""What the two nodes of this package share: verified snapshot, message conversion, orderly process end."""

from __future__ import annotations

import os
import signal
import time
from typing import Any, Callable

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions

from billiebot_base.authorization import Envelope
from billiebot_base.driver_config import verified_snapshot
from billiebot_base.node_support import NodeStatusPublisher, software_version
from billiebot_interfaces.msg import MotionEnvelope

PARAMETERS = ("effective_dir", "configuration_identity", "snapshot_identity", "data_source", "host_id")


def parameters(node: Node, names: tuple[str, ...]) -> dict[str, str]:
    return {p: node.declare_parameter(p, "").value for p in names}


def snapshot(p: dict[str, str]) -> dict[str, Any]:
    return verified_snapshot(p["effective_dir"], p["configuration_identity"], p["snapshot_identity"], p["data_source"], os.environ)


def status_publisher(node: Node, p: dict[str, str]) -> NodeStatusPublisher:
    return NodeStatusPublisher(node, p["data_source"], p["host_id"], software_version("billiebot_safety"))


def envelope_message(e: Envelope) -> MotionEnvelope:
    return MotionEnvelope(envelope_id=e.envelope_id, max_linear_velocity=e.linear, max_angular_velocity=e.angular, max_wheel_speed=e.wheel,
                          max_linear_acceleration=e.linear_acceleration, max_angular_acceleration=e.angular_acceleration)


def run(factory: Callable[[], Node], argv: list[str] | None) -> int:
    """Spins the node until SIGINT or SIGTERM. The signals are not given to rclpy, which would end the context before
    the node has published its last messages (`node.finish`)."""
    def stop(signum, frame):
        for s in (signal.SIGINT, signal.SIGTERM):
            signal.signal(s, signal.SIG_IGN)
        raise KeyboardInterrupt
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, stop)
    rclpy.init(args=argv, signal_handler_options=SignalHandlerOptions.NO)
    node = factory()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.finish()
        time.sleep(0.05)                              # let the middleware send them
    finally:
        node.destroy_node()
        rclpy.shutdown()
    return 0
