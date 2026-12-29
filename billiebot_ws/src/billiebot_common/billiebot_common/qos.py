"""QoS profiles of the interface register (SW §11.3), for every V2 node on both hosts.

  profile    reliability  history      durability       used by (this increment)
  Q-CMD      reliable     keep last 1  volatile         IF-ROS-02, -03, -04, -21; deadline = 2 x nominal period
  Q-SENSOR   best effort  keep last 5  volatile         IF-ROS-10, -13, -14
  Q-STATE    reliable     keep last 10 volatile         IF-ROS-05 to -08, -11, -35
  Q-LATCHED  reliable     keep last 1  transient local  IF-ROS-12, -16, -17, -23, -26, -38 (publishers)

IF-ROS-01 has a standard Nav2 publisher, which offers no deadline; a subscriber that requests one would not be
connected. Q_CMD_UNTIMED is Q-CMD without the deadline; the arbiter checks the age of every sample itself.
A topic with several latched publishers (IF-ROS-23) is subscribed with Q_LATCHED_MANY: with a depth of 1 a late joiner
would keep one publisher's sample only.

A subscriber deadline shorter than the publisher's offer makes the pair incompatible, so publisher and
subscriber of a Q-CMD interface use the same function with the interface's nominal rate.
"""

from __future__ import annotations

from rclpy.duration import Duration
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

NOMINAL_RATE_HZ = {"/motion/cmd_manual": 10.0, "/motion/cmd_authorized": 30.0, "/safety/motion_authorization": 10.0,
                   "/operator/heartbeat": 2.0}


def q_cmd(nominal_rate_hz: float) -> QoSProfile:
    if not nominal_rate_hz > 0:
        raise ValueError("nominal rate must be > 0")
    return QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE,
                      history=HistoryPolicy.KEEP_LAST, depth=1,
                      deadline=Duration(nanoseconds=round(2e9 / nominal_rate_hz)))


Q_SENSOR = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, durability=DurabilityPolicy.VOLATILE,
                      history=HistoryPolicy.KEEP_LAST, depth=5)
Q_STATE = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE,
                     history=HistoryPolicy.KEEP_LAST, depth=10)
Q_LATCHED = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                       history=HistoryPolicy.KEEP_LAST, depth=1)
Q_LATCHED_MANY = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                            history=HistoryPolicy.KEEP_LAST, depth=50)
Q_CMD_UNTIMED = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.VOLATILE,
                           history=HistoryPolicy.KEEP_LAST, depth=1)
