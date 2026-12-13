"""IF-ROS-26 /system/runtime_identity QoS contract (SW §30.5; owner decision OD-INC2-01).

  side         reliability  durability       history    depth
  publisher    reliable     transient local  keep last  1    (Q-LATCHED: each host latches its own sample)
  subscriber   reliable     transient local  keep last  10   (IF_ROS_26_SUBSCRIBER)

Every expected host publishes its own start-up identity on the one topic. With a subscriber depth of 1,
a late joiner to which several hosts' latched samples are delivered together can keep only one of
them; depth 10 holds every host of the system with margin. A consumer keeps the most recent identity
of EACH expected host separately: receiving one host's identity establishes neither compatibility nor
readiness for the others (cross-host evaluation is the supervisor's, INC-4).
"""

from __future__ import annotations

from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

TOPIC = "/system/runtime_identity"
Q_LATCHED = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                       history=HistoryPolicy.KEEP_LAST, depth=1)
IF_ROS_26_SUBSCRIBER_DEPTH = 10
IF_ROS_26_SUBSCRIBER = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                                  history=HistoryPolicy.KEEP_LAST, depth=IF_ROS_26_SUBSCRIBER_DEPTH)
