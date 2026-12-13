"""host_monitor (identity publication only, INC-2): publishes IF-ROS-26 /system/runtime_identity.

One per host. At start-up it collects the host's runtime identity (collector.collect) from the
resolved configuration snapshot the launch produced, publishes it once on /system/runtime_identity
with Q-LATCHED QoS (reliable, keep last 1, transient local) so that a late joiner receives it, and
optionally writes the structured start-up artifact. It then stays up, holding the latched sample.

IF-ROS-26 QoS (owner decision OD-INC2-01): the publisher is Q-LATCHED with depth 1; subscribers use
qos.IF_ROS_26_SUBSCRIBER (depth 10) and keep each host's identity separately (see qos.py).

Parameters (all explicit; there is no default host or data source):
  host_id                  host name carried in the message (e.g. jetson, pi, or a synthetic E2 name)
  data_source              PHYSICAL | SIMULATED | MOCK | REPLAY
  effective_dir            the resolver output directory this launch resolved (resolve_for_launch)
  configuration_identity   from the resolver's ros/all_nodes.yaml overlay; must equal the snapshot
  snapshot_identity        digest of the complete resolved snapshot, status included, computed by the
                           launch from its own in-memory resolution; must equal the snapshot
  deployment_profile       requested profile name (reported; not established until #97)
  detector_model_file, acoustic_model_file, acoustic_class_map_file
                           explicit asset files to hash (empty: not established)
  artifact_file            where to create the JSON start-up artifact (empty: none; never replaced)

If the identity cannot be collected (missing host or data source, PHYSICAL under the non-physical
execution contract, a snapshot that fails its integrity check, is not the launch's, or carries
malformed or inconsistent firmware or qualification status) the node logs why and exits non-zero
without publishing:
an identity is never fabricated. Out of scope here: the rest of host_monitor (resources,
temperatures, clock monitoring), comparison between hosts (supervisor, INC-4), qualification
enforcement (INC-5) and persistence (record store, INC-7).
"""

from __future__ import annotations

import sys

import rclpy
from rclpy.node import Node

from billiebot_interfaces.msg import RuntimeIdentity

from .collector import IdentityError, collect, write_artifact
from .message import to_message
from .qos import IF_ROS_26_SUBSCRIBER, Q_LATCHED, TOPIC  # noqa: F401 - TOPIC and the QoS are re-exported

PARAMETERS = ("host_id", "data_source", "effective_dir", "configuration_identity", "snapshot_identity",
              "deployment_profile",
              "detector_model_file", "acoustic_model_file", "acoustic_class_map_file", "artifact_file")


class HostMonitor(Node):
    def __init__(self) -> None:
        super().__init__("host_monitor")
        for p in PARAMETERS:
            self.declare_parameter(p, "")
        v = {p: self.get_parameter(p).get_parameter_value().string_value for p in PARAMETERS}
        self.artifact = collect(
            v["effective_dir"] or ".", host=v["host_id"], data_source=v["data_source"],
            configuration_identity=v["configuration_identity"] or None,
            snapshot_identity=v["snapshot_identity"] or None, deployment_profile=v["deployment_profile"],
            assets={"detector_model": v["detector_model_file"] or None, "acoustic_model": v["acoustic_model_file"] or None,
                    "acoustic_class_map": v["acoustic_class_map_file"] or None})
        if v["artifact_file"]:
            write_artifact(self.artifact, v["artifact_file"])
        self.publisher = self.create_publisher(RuntimeIdentity, TOPIC, Q_LATCHED)
        self.publisher.publish(to_message(self.artifact))
        e = self.artifact["elements"]
        self.get_logger().info(
            f"runtime identity published on {TOPIC}: host {v['host_id']}, data source {v['data_source']}, "
            f"configuration {e['configuration_identity']['value']}, commit {e['repository_commit']['value'] or 'not established'}")


def main(argv: list[str] | None = None) -> int:
    rclpy.init(args=argv)
    node = None
    try:
        try:
            node = HostMonitor()
        except (IdentityError, OSError) as exc:
            rclpy.logging.get_logger("host_monitor").error(f"runtime identity not published: {exc}")
            return 1
        rclpy.spin(node)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())
