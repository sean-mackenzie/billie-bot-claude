"""QoS profiles of the interface register (SW §11.3), for every V2 node on both hosts.

  profile    reliability  history      durability       used by (this increment)
  Q-CMD      reliable     keep last 1  volatile         IF-ROS-03, -04; deadline = 2 x nominal period
  Q-SENSOR   best effort  keep last 5  volatile         IF-ROS-13, -14
  Q-STATE    reliable     keep last 10 volatile         IF-ROS-05, -06, -07, -11
  Q-LATCHED  reliable     keep last 1  transient local  IF-ROS-12, -23, -26 (publishers)

A subscriber deadline shorter than the publisher's offer makes the pair incompatible, so publisher and
subscriber of a Q-CMD interface use the same function with the interface's nominal rate.
"""

from __future__ import annotations

from rclpy.duration import Duration
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

NOMINAL_RATE_HZ = {"/motion/cmd_authorized": 30.0, "/safety/motion_authorization": 10.0}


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
