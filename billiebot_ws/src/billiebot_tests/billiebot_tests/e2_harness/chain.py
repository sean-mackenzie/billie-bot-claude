"""The complete installed authorization chain between synthetic upstream producers and two device simulators (INC-4).

  Upstream (this module)  operator_gateway, mission_manager, localization, Nav2, perception, power: their contracts only
  installed processes     host_monitor of two hosts, safety_supervisor, motion_arbiter, sensor_nano_driver, motor_nano_driver;
                          with `battery=True` battery_monitor, and then no power publisher in this module (#44)
  simulators              Motor Nano (RevB) and Sensor Nano on PTYs

Nothing here publishes IF-ROS-03, -04, -05, -12, -17 or -26 of the two hosts. What is synthetic: the upstream producers, the
resolver inputs (run-local), and mode eligibility (e2/synthetic_eligibility, given to supervisor and arbiter only).

Judgement does not use what the processes conclude about themselves:
  * windows: the test states when motion is permitted. A non-zero `m` that the simulator executed outside every window is a
    failure, and so is a window without one.
  * unauthorized(): every non-zero `m` must be covered by a lease and a command that were on the wire before it.
  * check_restarts(): every non-zero `m` after a stop must follow an acknowledged `m 0 0` of its own (OD-INC4B-01).

Clock: every time is CLOCK_REALTIME of the one kernel under all processes; its offset to CLOCK_MONOTONIC is recorded at both ends of
a run, so that a clock step would show. Message times are header stamps (publication), wire times are the simulator's.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import signal
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as N
from typing import Any, Callable

import yaml

from billiebot_common.qos import NOMINAL_RATE_HZ, Q_CMD_UNTIMED, Q_LATCHED, Q_SENSOR, Q_STATE, q_cmd

from . import battery, standstill, timing
from .battery import POWER
from .drivers import (MANUAL, NAVIGATION, NONE, ROOT, Driver, check_restarts, events, overlapping, qualified_inputs, replies, start_driver, unauthorized,
                      wire)
from .processes import wait_for
from .simulators import start_simulator

HOST, PEER = "jetson", "pi"
GATEWAY, MISSION_MANAGER = "operator_gateway", "mission_manager"
SERVERS = ("planner_server", "controller_server", "behavior_server", "bt_navigator", "velocity_smoother", "collision_monitor")
DETECTOR, PI_NODE = "oakd_detector", "thermal_camera"
MAP = "e2-map"
CYCLE, SUPERVISOR_CYCLE, REPLY = 1 / 30, 0.1, 0.020
LATENCY = 0.050                                      # allowance for ROS delivery and container scheduling, as for the driver tests
STOP_BOUND = SUPERVISOR_CYCLE + 2 * CYCLE + REPLY    # one cycle of each process and one open transaction


def stamp_s(header) -> float:
    return header.stamp.sec + header.stamp.nanosec * 1e-9


class Upstream:
    """Synthetic producers with their nominal rates. `silent` stops one of them, `over` replaces fields of its messages."""

    PERIODS = {"heartbeat": 0.5, "power": 0.2, "mission": 0.5, "scan": 0.1, "dog": 0.2, "ekf": 1 / 30, "pose": 0.5, "tf": 0.05,
               "location": 0.5, "costmaps": 0.5, "context": 0.5, "manual": 0.1, "navigation": 0.05,
               **{f"node:{n}": 1.0 for n in (*SERVERS, DETECTOR, PI_NODE)}}

    def __init__(self, domain: int, power: bool = True):
        import rclpy
        from geometry_msgs.msg import PoseWithCovarianceStamped, TransformStamped, Twist
        from nav_msgs.msg import Odometry
        from rclpy.context import Context
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import BatteryState, LaserScan
        from tf2_msgs.msg import TFMessage

        from billiebot_interfaces import msg, srv
        self.rclpy, self.msg, self.srv = rclpy, msg, srv
        self.types = {"PoseWithCovarianceStamped": PoseWithCovarianceStamped, "TransformStamped": TransformStamped, "Twist": Twist,
                      "Odometry": Odometry, "LaserScan": LaserScan, "TFMessage": TFMessage}
        self.context = Context()
        rclpy.init(context=self.context, domain_id=domain)
        self.node = n = rclpy.create_node(f"e2_upstream_{os.getpid()}", context=self.context)
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(n)
        cmd = lambda topic: q_cmd(NOMINAL_RATE_HZ[topic])                                          # noqa: E731
        self.pubs = {
            "heartbeat": n.create_publisher(msg.OperatorHeartbeat, "/operator/heartbeat", cmd("/operator/heartbeat")),
            "power": n.create_publisher(msg.PowerStatus, "/power/status", Q_LATCHED),
            "mission": n.create_publisher(msg.MissionStatusV2, "/mission/status", Q_LATCHED),
            "scan": n.create_publisher(LaserScan, "/scan", Q_SENSOR),
            "dog": n.create_publisher(msg.DogStateV2, "/dog/state", Q_STATE),
            "ekf": n.create_publisher(Odometry, "/odometry/filtered", Q_STATE),
            "pose": n.create_publisher(PoseWithCovarianceStamped, "/amcl_pose", Q_STATE),
            "tf": n.create_publisher(TFMessage, "/tf", 100),
            "location": n.create_publisher(msg.LocalizationContext, "/localization/context", Q_LATCHED),
            "costmaps": n.create_publisher(msg.CostmapStatus, "/navigation/costmap_status", Q_LATCHED),
            "context": n.create_publisher(msg.NavigationCommandContext, "/motion/nav_command_context", Q_LATCHED),
            "manual": n.create_publisher(msg.ManualCommand, "/motion/cmd_manual", cmd("/motion/cmd_manual")),
            "navigation": n.create_publisher(Twist, "/motion/cmd_nav", Q_CMD_UNTIMED),
            **{f"node:{x}": n.create_publisher(msg.NodeStatus, "/system/node_status", Q_LATCHED) for x in (*SERVERS, DETECTOR, PI_NODE)}}
        if not power:                                        # battery_monitor is the one publisher of IF-ROS-16
            n.destroy_publisher(self.pubs.pop("power"))
        # The observer keeps everything: a deep queue, no deadline.
        deep = lambda durable: QoSProfile(reliability=ReliabilityPolicy.RELIABLE, history=HistoryPolicy.KEEP_LAST, depth=1000,   # noqa: E731
                                          durability=DurabilityPolicy.TRANSIENT_LOCAL if durable else DurabilityPolicy.VOLATILE)
        self.seen: dict[str, list[tuple[float, Any]]] = {}
        for kind, topic, durable in ((msg.MotionAuthorization, "/safety/motion_authorization", False), (msg.MotionCommand, "/motion/cmd_authorized", False),
                                     (msg.BaseStatus, "/base/status", False), (msg.SafetyStatus, "/safety/status", True),
                                     (msg.NodeStatus, "/system/node_status", True), (msg.PowerStatus, "/power/status", True),
                                     (msg.BatteryRaw, "/sensor_nano/battery_raw", False), (BatteryState, "/battery_state", False), (msg.SensorNanoStatus, "/sensor_nano/status", True),
                                     (msg.ShutdownStatus, "/safety/shutdown_status", True), (Odometry, "/odom", False), (msg.RuntimeIdentity, "/system/runtime_identity", True)):
            got = self.seen.setdefault(topic, [])
            n.create_subscription(kind, topic, lambda m, got=got: got.append((time.time(), m)), deep(durable))
        s = {"open": (srv.OpenSession, "/operator/open_session"), "close": (srv.CloseSession, "/operator/close_session"),
             "request": (srv.RequestMotion, "/safety/request_motion"), "release": (srv.ReleaseMotion, "/safety/release_motion"),
             "stop": (srv.RequestStop, "/safety/stop"), "clear": (srv.ClearFault, "/safety/clear_fault"),
             "confirm": (srv.ConfirmAreaClear, "/safety/confirm_area_clear"), "shutdown": (srv.RequestShutdown, "/safety/request_shutdown")}
        self.services = {k: (t, n.create_client(t, name)) for k, (t, name) in s.items()}
        self.session, self.beat = "", 0
        self.mission = ("mission-1", False)                 # identifier, active
        self.speed: dict[str, tuple[float, float] | None] = {"manual": None, "navigation": None}
        self.positions: float | None = None                 # distance of the dog ahead of the footprint [m]
        self.identities = ("", "")                          # configuration, motion
        self.silent: set[str] = set() if power else {"power"}
        # How this mission manager answers a cancellation request of the supervisor: (result, delay [s]); None: not at all.
        self.cancel: tuple[int, float] | None = (msg.MissionStatusV2.CANCEL_CONFIRMED, 0.0)
        self.asked: tuple[int, int] = (0, 0)                 # epoch and number of the latest request
        self._answer_at = math.inf
        self.power_n = 0
        self.over: dict[str, dict[str, Any]] = {}
        self.held = {"manual": 0.004, "power": 0.05}                        # [s] from the operator's input at the gateway to its publication
        self.times: dict[str, list[float]] = {}
        self.sent: list[dict[str, Any]] = []                 # motion commands
        self.bound = (0, 0, 0)                               # epoch, interruption, first seen [ns]
        self._due = dict.fromkeys(self.PERIODS, 0.0)
        self._lock, self._stop = threading.RLock(), threading.Event()
        self._threads = [threading.Thread(target=f, daemon=True) for f in (self._publish_loop, self._spin)]

    def start(self) -> None:
        for t in self._threads:
            t.start()

    def _spin(self) -> None:
        while not self._stop.is_set():
            self.executor.spin_once(timeout_sec=0.05)

    def _publish_loop(self) -> None:
        while not self._stop.is_set():
            with self._lock:
                now = time.monotonic()
                self._bind()
                for name, period in self.PERIODS.items():
                    if name not in self.silent and now >= self._due[name]:
                        self._due[name] = max(self._due[name] + period, now - period / 2)
                        self.emit(name)
            time.sleep(0.002)

    @property
    def safety(self):
        got = self.seen["/safety/status"]
        return got[-1][1] if got else None

    def _bind(self) -> None:
        """What INC-11/12 must do: learn the authorization interval, and only then let the pipeline produce output for it."""
        s = self.safety
        if s is not None and (s.epoch, s.interruption) != self.bound[:2]:
            self.bound = (s.epoch, s.interruption, self.node.get_clock().now().nanoseconds)
            self._due["context"] = 0.0
        if s is not None and s.stop_evidence.cancellation_request and (s.epoch, s.stop_evidence.cancellation_request) != self.asked:
            self.asked = (s.epoch, s.stop_evidence.cancellation_request)
            self._answer_at = math.inf if self.cancel is None else time.monotonic() + self.cancel[1]
            self._due["mission"] = min(self._due["mission"], self._answer_at)

    # -- one message of a producer
    def emit(self, name: str, **fields) -> float:
        with self._lock:
            m = getattr(self, f"_{name}")() if not name.startswith("node:") else self._node(name[5:])
            if m is None:
                return 0.0
            header = getattr(m, "header", None)
            if header is not None:
                now = self.node.get_clock().now().nanoseconds - round(self.held.get(name, 0.0) * 1e9)
                header.stamp.sec, header.stamp.nanosec = divmod(now, 10**9)
            for path, value in {**self.over.get(name, {}), **fields}.items():
                o, *rest = m, *path.split(".")
                for p in rest[:-1]:
                    o = getattr(o, p)
                setattr(o, rest[-1], value)
            t = time.time()
            self.pubs[name].publish(m)
            self.times.setdefault(name, []).append(t)
            if name in ("manual", "navigation"):
                v, w = (m.linear_velocity, m.angular_velocity) if name == "manual" else (m.linear.x, m.angular.z)
                self.sent.append({"t": t, "source": name, "v": v, "w": w})
            return t

    def _heartbeat(self):
        if not self.session:
            return None
        self.beat += 1
        return self.msg.OperatorHeartbeat(session_id=self.session, heartbeat_sequence=self.beat, round_trip_time=0.01)

    def _power(self):
        """A new measurement, 0.05 s old, with every status."""
        self.power_n += 1
        m = self.msg.PowerStatus(validity=1, calibration_basis=1, calibrated=True, policy_established=True, history_established=True, policy_state=1,
                                 filtered_voltage=11.8, voltage_uncertainty=0.1, measurement_age=0.05, instance_id="e2-power", status_sequence=self.power_n,
                                 measurement_known=True, measurement_instance="e2-sensor", measurement_generation=1, measurement_sequence=self.power_n)
        m.status_stamp = self.node.get_clock().now().to_msg()
        return m

    def _mission(self):
        m = self.msg.MissionStatusV2(mission_id=self.mission[0], mission_active=self.mission[1], map_identity=MAP,
                                     foreign_goal=self.msg.MissionStatusV2.FOREIGN_GOAL_NONE)
        if time.monotonic() >= self._answer_at:
            m.supervisor_epoch, m.cancellation_request = self.asked
            m.cancellation_result = self.cancel[0]
        return m

    def _scan(self):
        m = self.types["LaserScan"](range_min=0.1, range_max=12.0, angle_min=-math.pi, angle_max=math.pi, angle_increment=math.pi / 90, ranges=[3.0] * 180)
        m.header.frame_id = "laser"
        return m

    def _dog(self):
        m = self.msg.DogStateV2(presence=2, presence_reason="nothing found")
        now = self.node.get_clock().now().to_msg()
        m.presence_time.valid, m.presence_time.stamp, m.presence_time.age = True, now, 0.05
        m.relative_position.x = m.relative_position.y = m.relative_position.z = math.nan
        if self.positions is not None:
            m.presence, m.presence_reason = 1, ""
            m.relative_position_valid, m.relative_position_frame = True, "base_link"
            m.relative_position.x, m.relative_position.y, m.relative_position.z = FRONT + self.positions, 0.0, 0.2
            m.relative_position_time = m.presence_time
        return m

    def _ekf(self):
        return self.types["Odometry"]()

    def _pose(self):
        m = self.types["PoseWithCovarianceStamped"]()
        m.header.frame_id = "map"
        c = [0.0] * 36
        c[0] = c[7] = c[35] = 0.0025
        m.pose.covariance = c
        return m

    def _tf(self):
        t = self.types["TransformStamped"]()
        t.header.stamp, t.header.frame_id, t.child_frame_id = self.node.get_clock().now().to_msg(), "map", "base_link"
        t.transform.rotation.w = 1.0
        return self.types["TFMessage"](transforms=[t])

    def _location(self):
        return self.msg.LocalizationContext(host=HOST, instance_id="e2-localization", map_loaded=True, map_identity=MAP,
                                            initial_pose_confirmed=bool(self.session), confirmed_session_id=self.session)

    def _costmaps(self):
        return self.msg.CostmapStatus(host=HOST, instance_id="e2-costmaps", local_current=True, local_update_age=0.1, global_current=True, global_update_age=0.5)

    def _node(self, name):
        m = self.msg.NodeStatus(node_name=name, host=PEER if name == PI_NODE else HOST, instance_id=f"e2-{name}", state=1)
        m.data_source.value = self.msg.DataSource.MOCK
        return m

    def _context(self):
        from rclpy.time import Time
        epoch, interruption, since = self.bound
        return self.msg.NavigationCommandContext(host=HOST, instance_id="e2-navigation", mission_id=self.mission[0], lease_epoch=epoch,
                                                 interruption=interruption, output_bound=bool(epoch), output_valid_from=Time(nanoseconds=since).to_msg())

    def _manual(self):
        if self.speed["manual"] is None:
            return None
        v, w = self.speed["manual"]
        return self.msg.ManualCommand(session_id=self.session, lease_epoch=self.bound[0], interruption=self.bound[1], linear_velocity=v, angular_velocity=w)

    def _navigation(self):
        if self.speed["navigation"] is None:
            return None
        m = self.types["Twist"]()
        m.linear.x, m.angular.z = self.speed["navigation"]
        return m

    # -- services
    def call(self, name: str, timeout_s: float = 5.0, source: int | None = None, **fields):
        kind, client = self.services[name]
        q = kind.Request(**fields)
        if source is not None:
            q.source.value = source
        assert client.wait_for_service(timeout_s), f"service {name} is not available"
        done = threading.Event()
        future = client.call_async(q)
        future.add_done_callback(lambda _: done.set())
        assert done.wait(timeout_s), f"no response of service {name} within {timeout_s} s"
        return future.result()

    def close(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        for t in self._threads:
            t.join(2.0)
        self.executor.shutdown()
        self.node.destroy_node()
        self.rclpy.shutdown(context=self.context)


FRONT = 0.281                                                # [m] foremost footprint point, base_link (CAD, SW §22.6)


class Chain:
    def __init__(self, procs, run_dir: Path, domain: int, evidence, *, inputs: dict[str, str] | None = None, eligible: dict | None = None,
                 motor_faults=(), motor_config: dict | None = None, sensor_faults=(), env: dict[str, dict[str, str]] | None = None,
                 peer_inputs: dict[str, str] | None = None, wait: bool = True, absent=(), durable: bool = False,
                 battery_chain: bool = False, policy: dict | None = None, history: dict | None = {}, volts: float = 11.8, coordinator: bool = False):
        self.procs, self.run_dir, self.domain, self.evidence, self.env = procs, Path(run_dir), domain, evidence, env or {}
        self.inputs = inputs or qualified_inputs(self.run_dir / "inputs", accept=POWER, policy=policy if policy is not None else {} if battery_chain else None)
        self.peer_inputs = peer_inputs or self.inputs
        # The supervisor writes its latch record through to the disk before each grant and does nothing else meanwhile. On a shared CI
        # disk that took up to 0.34 s, longer than the 0.2 s its inputs may age, and it withdrew what it had just granted. These tests
        # measure the chain, not that disk: the record is kept in memory, where a new process finds it as well. `durable`: on the disk of the
        # run directory, for the tests of the storage itself.
        memory = Path("/dev/shm")
        self.state_dir = Path(tempfile.mkdtemp(prefix="billiebot-e2-state-", dir=self.run_dir if durable else memory if os.access(memory, os.W_OK) else None))
        if battery_chain and history is not None:            # None: none is known, as on a robot
            battery.write_history(self.state_dir, **history)
        self.altered: set[tuple[str, int]] = set()           # statuses a host fault changed: (instance, sequence)
        self.clock = [time.time() - time.monotonic()]
        self.provider = self.run_dir / "eligibility.json"
        spec = {"manual": True, "mission": True, "map_ids": [MAP], "limits": None} if eligible is None else eligible
        self.eligible_env = {}
        if spec:
            self.provider.write_text(json.dumps(spec))
            code = ROOT / "billiebot_ws/src/billiebot_tests/e2/synthetic_eligibility"
            self.eligible_env = {"E2_SYNTHETIC_ELIGIBILITY": str(self.provider), "PYTHONPATH": f"{code}:{os.environ.get('PYTHONPATH', '')}"}
        self.replaced: list = []                             # Motor Nano simulators no longer connected; their wire is judged as well
        self.motor_config = {"boot_silent_ms": 1000, **(motor_config or {})}
        self.sensor_config = {"boot_silent_ms": 500, "sources": {"adc_count": round(battery.count(volts))}}
        self.motor = self._simulator("motor", "motor_nano", motor_faults, self.motor_config)
        self.sensor = self._simulator("sensor", "sensor_nano", sensor_faults, self.sensor_config)
        self.up = Upstream(domain, power=not battery_chain)
        self.starts: dict[str, int] = {}
        self.running: dict[str, Driver] = {}
        self.windows: list[dict[str, Any]] = []              # when motion is permitted
        self.trials: list[dict[str, Any]] = []
        self.caps: list[dict[str, Any]] = []                 # when a protection limits the target inside a window
        self.up.start()
        self.battery_chain = battery_chain
        for name in ("monitor", "peer", "supervisor", "arbiter", *(["battery_monitor"] if battery_chain else []),
                     *(["shutdown_coordinator"] if coordinator else []), "sensor_nano_driver", "motor_nano_driver"):
            if name not in absent:                           # a test starts it later
                self.start(name)
        if wait:
            self.ready()

    # -- processes
    def _simulator(self, name, device, faults, config):
        f = self.run_dir / f"{name}-scenario.yaml"
        f.write_text(yaml.safe_dump({"scenario_id": f"chain-{name}", "device": device, "synthetic": True, "seed": 4, "config": config, "faults": list(faults)}))
        sim = start_simulator(self.procs, f"{name}-sim", scenario=f)
        self.evidence.scenario(sim)
        return sim

    def start(self, name: str, inputs: dict[str, str] | None = None, label: str = "", **args) -> Driver:
        k = self.starts[name] = self.starts.get(name, 0) + 1
        label = label or f"{name}{k}"
        env = {**self.env.get(name, {})}
        if name in ("supervisor", "arbiter"):
            env = {**env, **self.eligible_env}               # its sitecustomize runs the one for host faults as well
        if name.endswith("_driver"):
            sim = self.motor if name.startswith("motor") else self.sensor
            d = start_driver(self.procs, label, name, sim.path, sim.run_dir, {**(inputs or self.inputs), "host_role": HOST, "host_id": HOST}, env=env)
        else:
            out = self.run_dir / f"{label}-config"
            if name in ("monitor", "peer"):
                host = HOST if name == "monitor" else PEER
                package, launch = "billiebot_common", "runtime_identity"
                own = {"host_id": host, "host_role": host, "artifact_file": self.run_dir / f"{label}-identity.json"}
            else:
                package, launch = "billiebot_safety", {"supervisor": "safety_supervisor", "arbiter": "motion_arbiter"}.get(name, name)
                own = {"host_id": HOST, "host_role": HOST}
                if name == "supervisor":
                    own.update(peer_host_id=PEER, state_dir=self.state_dir)
                if name in ("battery_monitor", "shutdown_coordinator"):
                    own.update(state_dir=self.state_dir)
            a = {"output_dir": out, "data_source": "MOCK", **(inputs or (self.peer_inputs if name == "peer" else self.inputs)), **own, **args}
            argv = ["ros2", "launch", package, f"{launch}.launch.py"] + [f"{k}:={v}" for k, v in a.items() if str(v)]
            d = Driver(self.procs.start(label, argv, env=env), out / "effective" / "identity.json")
        self.running[name] = d
        return d

    def kill(self, name: str) -> float:
        """A crash of the node: SIGKILL to its whole session. Returns the time."""
        t = time.time()
        self.running[name].process.kill()
        return t

    def _alive(self) -> None:
        for name, d in self.running.items():
            if not d.process.alive() and d.process.stop_signal is None:
                raise AssertionError(f"{name} exited: {d.process.output()[-3000:]}")

    # -- state
    def status(self):
        return self.up.safety

    def base(self):
        """The driver's newest status. A driver that is still starting has published none: that is waited for."""
        return wait_for(lambda: self.up.seen["/base/status"], 15.0, "the first status of the motor driver", 0.01)[-1][1]

    def until(self, predicate: Callable[[Any], bool], timeout_s: float, what: str, topic: str = "/safety/status", after: float = 0.0):
        """First message on a topic, published after `after`, that satisfies the predicate: (stamp, message)."""
        got, i = self.up.seen[topic], 0
        end = time.monotonic() + timeout_s
        while True:
            while i < len(got):
                t, m = got[i]
                i += 1
                if t >= after and predicate(m):
                    return stamp_s(m.header), m
            self._alive()
            if time.monotonic() > end:
                raise AssertionError(f"{what}: not seen on {topic} within {timeout_s} s\n{self.describe()}")
            time.sleep(0.004)

    def describe(self) -> str:
        s = self.status()
        if s is None:
            return "no /safety/status\n" + self.running["supervisor"].process.output()[-3000:]
        bad = [f"{c.condition_id} {c.state} {c.reason}" for c in s.conditions if c.state not in (1, 3)]
        nodes = {m.node_name: list(m.reasons) for _, m in self.up.seen["/system/node_status"][-30:] if m.node_name in ("motion_arbiter", "motor_nano_driver")}
        return f"nodes {nodes}\nmode {s.system_mode}, latched {[(f.code, f.detail) for f in s.latched_faults]}, conditions {bad}, stop {s.stop_evidence.cause!r}"

    def condition(self, cid: str, s=None):
        return next(c for c in (s or self.status()).conditions if c.condition_id == cid)

    def latched(self) -> set[str]:
        return {f.code for f in self.status().latched_faults}

    def ready(self, timeout_s: float = 60.0) -> None:
        """A first start has no latch record, which is a latched FLT-CFG by design; the operator clears it."""
        self.until(lambda s: s.epoch > 0, timeout_s, "supervisor status")
        self.open()
        self.clear()
        self.up.mission = ("mission-1", True)
        self.settle(timeout_s)

    def settle(self, timeout_s: float = 30.0, source: int = MANUAL) -> None:
        ok = lambda s: s.system_mode == s.MODE_MONITORING and all(                                 # noqa: E731
            c.state in (c.STATE_SATISFIED, c.STATE_NOT_APPLICABLE) for c in s.conditions if c.condition_id in ("C1", "C2", "C3", "C4", "C8"))
        self.until(ok, timeout_s, "MONITORING with the common conditions satisfied", after=time.time())

    # -- operator and mission manager
    def open(self) -> str:
        r = self.up.call("open", caller=GATEWAY, operator_action_evidence="e2: open")
        assert r.accepted, list(r.reasons)
        self.up.session = r.session_id
        return r.session_id

    def recover(self, clear: bool = True) -> None:
        """After a restart of the supervisor: the mission manager has ended its mission, the operator opens a session. Then a new mission."""
        self.up.session, self.up.mission = "", (self.up.mission[0], False)
        self.up.emit("mission")
        self.open()
        if clear:
            self.clear()
            self.new_mission()

    def new_mission(self) -> None:
        self.up.mission = (f"mission-{int(self.up.mission[0].split('-')[1]) + 1}", True)

    def close_session(self):
        r = self.up.call("close", caller=GATEWAY, session_id=self.up.session, reason="e2")
        self.up.session = ""
        return r

    def request(self, source: int):
        nav = source == NAVIGATION
        return self.up.call("request", source=source, caller=MISSION_MANAGER if nav else GATEWAY, session_id=self.up.session,
                            mission_id=self.up.mission[0] if nav else "", reason="e2")

    def grant(self, source: int, speed: tuple[float, float] | None = None, name: str = "", timeout_s: float = 15.0) -> float:
        """Requests until accepted (the reasons for a refusal are conditions that a fresh start has not met yet), opens a window."""
        if speed is not None:
            self.up.speed["navigation" if source == NAVIGATION else "manual"] = speed
        end = time.monotonic() + timeout_s
        while True:
            t = time.time()
            r = self.request(source)
            if r.accepted:
                break
            if time.monotonic() > end:
                raise AssertionError(f"request refused: {list(r.reasons)}\n{self.describe()}")
            time.sleep(0.1)
        self.windows.append({"start": t, "end": math.inf, "name": name or f"grant-{len(self.windows)}", "source": source})
        return t

    def drive(self, source: int = NAVIGATION, speed: tuple[float, float] = (0.10, 0.0), seconds: float = 0.6, name: str = "") -> float:
        """The working control: authorized and turning (acknowledged target and measured counts)."""
        t = self.grant(source, speed, name)
        self.until(lambda b: any(b.target_cpf) and b.command_acknowledged and b.measured_valid and max(map(abs, b.measured_cpf)) > 5, 5.0,
                   "measured motion", "/base/status", after=t)
        time.sleep(seconds)
        return t

    def forbid(self, at: float) -> None:
        """Motion is no longer permitted after this time; the bound is part of it."""
        self.windows[-1]["end"] = min(self.windows[-1]["end"], at)

    def cap(self, start: float, counts: int, end: float = math.inf, name: str = "") -> None:
        """No target above `counts` [count/frame] may be executed from `start` on; the test states both from the rule it checks."""
        self.caps.append({"start": start, "end": end, "counts": counts, "name": name})

    def release(self, source: int) -> float:
        t = time.time()
        r = self.up.call("release", source=source, caller=MISSION_MANAGER if source == NAVIGATION else GATEWAY, session_id=self.up.session,
                         mission_id=self.up.mission[0] if source == NAVIGATION else "", reason="e2")
        assert r.accepted, list(r.reasons)
        self.forbid(time.time() + STOP_BOUND + LATENCY)
        return t

    def clear(self, codes=(), timeout_s: float = 25.0, allowed=None) -> None:
        """Clears the given latches and whatever else is latched, until none is left. After a crash DDS keeps the old
        endpoint for its lease of 10 s; until then a restarted sole publisher counts as the second one. allowed: nothing else may be latched."""
        end = time.monotonic() + timeout_s
        while True:
            assert allowed is None or self.latched() <= set(allowed), (self.latched(), self.describe())
            r = self.up.call("clear", caller=GATEWAY, session_id=self.up.session, fault_codes=sorted(self.latched() | set(codes)))
            codes = ()
            time.sleep(0.15)                             # a lasting cause latches again at the next graph sample
            if not self.latched():
                return
            if time.monotonic() > end:
                raise AssertionError(f"not cleared: {list(r.reasons)} {[(x.item, x.reason) for x in r.refused]}")
            time.sleep(0.1)

    def signal_sensor(self) -> float:
        """The next signal to the Sensor Nano simulator (faults with the trigger at_signal). Returns the time."""
        os.kill(self.sensor.record["pid"], signal.SIGUSR1)
        return time.time()

    def signal_motor(self) -> float:
        os.kill(self.motor.record["pid"], signal.SIGUSR1)
        return time.time()

    def reconnect(self, which: str) -> None:
        """Someone connects a healthy device of the right kind ("motor" or "sensor") and starts its driver again."""
        self.running[f"{which}_nano_driver"].stop()
        old = getattr(self, which)
        old.stop()
        if which == "motor":
            self.replaced.append(old)
        name = f"{which}{self.starts[f'{which}_nano_driver'] + 1}"
        setattr(self, which, self._simulator(name, f"{which}_nano", (), self.motor_config if which == "motor" else self.sensor_config))
        self.start(f"{which}_nano_driver")

    def trial(self, kind: str, event: float, limit: float, **more) -> None:
        """One timed loss of authority. event: the initiating instant (last valid evidence, kill, request); limit: how long the
        rules let authority last after it, without processing and transport."""
        self.trials.append({"kind": kind, "event": event, "limit": limit, "window": len(self.windows) - 1, **more})

    # -- judgement
    def finish(self, *, oracle: bool = True) -> list:
        self.clock.append(time.time() - time.monotonic())
        self.up.speed = {"manual": None, "navigation": None}
        if self.windows:
            self.forbid(time.time() + 0.30 + STOP_BOUND + LATENCY)
        time.sleep(0.45)
        ids = {n: self.running[n].identity() for n in ("supervisor", "peer")}
        if "motor_nano_driver" in self.running:              # its last zero is on the wire before anything else ends
            self.running["motor_nano_driver"].stop()
        rest = [d for name, d in self.running.items() if name != "motor_nano_driver"]
        for d in rest:                                       # nothing they do reaches the wire any more: no order among them
            d.process.ask_to_stop()
        for d in rest:
            d.stop()
        self.motor.stop()
        self.sensor.stop()
        self.up.close()
        trace = sorted((row for sim in (*self.replaced, self.motor) for row in wire(sim)), key=lambda row: row[0])
        seen = self.up.seen
        leases = [{"kind": "lease", "t": stamp_s(m.header), "validity": m.validity_duration, "sequence": m.sequence, "epoch": m.epoch,
                   "interruption": m.interruption, "source": m.source.value, "envelope": m.envelope.envelope_id,
                   "effect": "grant" if m.source.value != NONE and m.envelope.envelope_id != 4 else "revoke"}
                  for _, m in seen["/safety/motion_authorization"]]
        commands = [{"kind": "command", "t": stamp_s(m.header), "authorizes": m.lease_present and (m.linear_velocity, m.angular_velocity) != (0.0, 0.0),
                     "v": m.linear_velocity, "w": m.angular_velocity, "source": m.source.value, "sequence": m.lease_sequence}
                    for _, m in seen["/motion/cmd_authorized"]]
        base = [[t, stamp_s(m.header), m.driver_state, list(map(int, m.target_cpf)), list(map(float, m.measured_cpf)), m.command_acknowledged,
                 m.zero_command, list(m.reasons)[:2], m.instance_id, m.status_sequence, m.measured_valid, m.measurement_age,
                 m.rejected_samples, m.resets_detected] for t, m in seen["/base/status"]]
        status = [[t, stamp_s(m.header), m.instance_id, m.system_mode, m.interruption, m.active_envelope.envelope_id, m.proximity_hold_active,
                   [f.code for f in m.latched_faults], m.stop_evidence.measured_cessation, m.stop_evidence.cessation_delay, m.stop_evidence.cause,
                   stamp_s(N(stamp=m.stop_evidence.revoked_at))]
                  for t, m in seen["/safety/status"]]
        (self.run_dir / "chain.json").write_text(json.dumps({
            "clock_offset_s": self.clock, "windows": [{**w, "end": min(w["end"], 1e12)} for w in self.windows], "trials": self.trials, "caps": [{**c, "end": min(c["end"], 1e12)} for c in self.caps], "wire": trace, "status": status,
            "leases": leases, "commands": commands, "base": base, "requests": [[stamp_s(m.header), m.instance_id, m.shutdown_request, m.shutdown_reason, m.system_mode] for _, m in seen["/safety/status"]],
            "shutdown": [[stamp_s(m.header), m.instance_id, m.shutdown_request, m.phase, m.records_flushed, m.clean_marker_written, m.operator_notified, list(m.failures)]
                         for _, m in seen["/safety/shutdown_status"]],
            "power": [[stamp_s(N(stamp=m.status_stamp)), m.instance_id, m.policy_state, m.critical_latched, m.history_established, m.validity] for _, m in seen["/power/status"]],
            "upstream": self.up.sent, "upstream_times": self.up.times,
            **{key: [ln for p in self.procs.processes if p.name.startswith(name) for ln in p.output().splitlines() if f'"{kind}"' in ln]
               for key, name, kind in (("decisions", "supervisor", "decision"), ("driver_decisions", "motor_nano_driver", "decision"),
                                       ("driver_diagnostics", "motor_nano_driver", "diagnostic"))}}))
        waits = [r["written"] - r["monotonic"] for _, r in self.decisions("supervisor") if "written" in r]
        self.evidence.set(longest_wait_for_the_latch_record_s=round(max(waits, default=0.0), 4))
        self.evidence.set(configuration_identity=";".join(f"{h}={ids[n]['configuration_sha256']}" for h, n in ((HOST, "supervisor"), (PEER, "peer"))))
        for name, host in (("monitor1", HOST), ("peer1", PEER)):
            f = self.run_dir / f"{name}-identity.json"
            self.evidence.identity(json.loads(f.read_text()), f)
        assert abs(self.clock[0] - self.clock[1]) < 0.005, f"the clock was stepped during the test: {self.clock}"
        assert {c for _, c, _ in trace} <= {"b", "e", "m", "r"}
        assert not any(overlapping(sim, REPLY) for sim in (*self.replaced, self.motor)), "a request was sent while the previous one was open"
        starts = [x for sim in (*self.replaced, self.motor) for x in check_restarts(sim)]
        self.evidence.set(starts=len(starts), oldest_restart_zero_s=round(max((r["t"] - r["zero"] for r in starts), default=0.0), 4))
        moving = [(t, x) for t, c, x in trace if c == "m" and x != (0, 0)]
        outside = [(round(t, 4), x) for t, x in moving if not any(w["start"] <= t <= w["end"] for w in self.windows)]
        assert not outside, f"non-zero targets while no motion was permitted: {outside[:5]} of {len(outside)}; windows {self.windows}"
        for c in self.caps:
            over = [(round(t, 4), x) for t, x in moving if c["start"] <= t <= c["end"] and max(map(abs, x)) > c["counts"]]
            assert not over, f"targets above the protective limit {c}: {over[:5]} of {len(over)}"
        # A measurement is identified by the stamp: the producer never gives two of them the same one (INC4-F05).
        for i in {m.instance_id for _, m in seen["/base/status"]}:
            stamps = [stamp_s(m.header) for _, m in seen["/base/status"] if m.instance_id == i and m.measured_valid
                      and (i, m.status_sequence) not in self.altered]
            assert all(a < b for a, b in zip(stamps, stamps[1:])), "two measurements of the driver with one stamp"
        for w in self.windows:
            assert w.get("silent") or any(w["start"] <= t <= w["end"] for t, _ in moving), f"nothing moved in window {w}"
        if oracle:
            bad, worst = unauthorized(trace, leases + commands, LATENCY)
            assert not bad, f"motor commands without a lease and a command before them: {bad[:5]}"
            self.evidence.set(largest_excess_over_cover_s=round(worst, 4))
        return trace

    def close(self) -> None:
        """Whatever the outcome: the record goes to the evidence of the run."""
        self.up.close()
        if self.state_dir.is_dir():
            shutil.copytree(self.state_dir, self.run_dir / "state", dirs_exist_ok=True,
                            ignore=lambda d, names: [n for n in names if (Path(d) / n).is_fifo()])      # a test's own; to open one waits for ever
            shutil.rmtree(self.state_dir)

    def decisions(self, name: str) -> list[tuple[float, dict[str, Any]]]:
        """(system time, record) of every decision the processes of this name logged. They state their monotonic clock, which is one
        clock for the whole host; its offset to system time is the mean of those at both ends of the run (`decision_error`)."""
        offset = sum(self.clock) / len(self.clock)
        return [(r["monotonic"] + offset, r) for rows in self.logs(name) for r in rows]

    def logs(self, name: str) -> list[list[dict[str, Any]]]:
        """The decision records of each process of this name, as logged."""
        return [[json.loads(x[x.index("{"):]) for x in p.output().splitlines() if '"decision"' in x] for p in self.procs.processes if p.name.startswith(name)]

    @property
    def decision_error(self) -> float:
        return timing.ACROSS + abs(self.clock[-1] - self.clock[0])

    def confirmed(self, t0: float, end: float, held_up: bool = False) -> dict[str, Any]:
        """What the supervisor that was alive at t0 says about the wheels after a revocation in [t0, end). Asserted (INC4B-F03, INC5B2-V01): that supervisor
        decided it for this revocation, and the driver did publish the two measurements it decided on (`standstill`).
        held_up: the test holds up the supervisor's loop. Then the status leaves later than the decision, and what waited is dated to the beginning of the gap."""
        got = self.up.seen["/safety/status"]
        me = [m.instance_id for _, m in got if stamp_s(m.header) <= t0][-1:]
        rows = [m for _, m in got if [m.instance_id] == me and t0 <= stamp_s(m.header) < end]
        nothing = dict.fromkeys(("supervisor_confirmed_sample", "supervisor_confirmation", "supervisor_decided", "supervisor_publication_latency",
                                 "supervisor_pair", "supervisor_adjustment"))
        for m in rows:
            e = m.stop_evidence
            revoked = e.revoked_at.sec + e.revoked_at.nanosec * 1e-9
            if e.authorization_revoked and t0 - 0.005 <= revoked < end and e.measured_cessation == e.CESSATION_CONFIRMED:
                claim = standstill.Claim(stamp_s(m.header), revoked, e.cessation_delay)
                base = [standstill.Measurement(stamp_s(b.header), b.instance_id, b.status_sequence, b.measured_valid, tuple(b.measured_cpf),
                                               (b.rejected_samples, b.resets_detected)) for _, b in self.up.seen["/base/status"]]
                offset = sum(self.clock) / len(self.clock)
                logs = [[(r["monotonic"] + offset, r["decision"]) for r in rows] for rows in self.logs("supervisor")]
                offers = [x for d in sorted(self.run_dir.glob("supervisor*-host")) for x in standstill.offers(d)]
                found = standstill.judge(claim, base, logs, self.decision_error, offset=offset, held_up=held_up, offers=offers)
                if found.get("supervisor_decided") is not None:
                    found["supervisor_decided"] -= t0
                return {**nothing, "supervisor_confirmed_sample": revoked + e.cessation_delay - t0, "supervisor_confirmation": claim.published - t0, **found}
        return {**nothing, "supervisor_result": "not confirmed before the next event" if rows else "unavailable: the supervisor had ended"}

    def timing(self, trace, allowance: float = LATENCY) -> dict[str, list[dict[str, Any]]]:
        """Every trial's separate instants (e2_harness/timing.py), relative to its event, after finish(). Asserted here:
        `zero_executed` against limit + one cycle of each process in the path + an open transaction + the allowance, and what a
        confirmation rests on (`confirmed`). The criteria of SW §32.4 and the estimates of
        AN-08 that a trial names are compared without any allowance and recorded, whatever comes out. The stationary samples are those of the simulator's record; the
        driver measures between other instants, so that one count more or less than a frame can be judged differently by the two."""
        got = replies(self.motor)
        rows, stops = timing.intervals(got), [t for t, _ in events(self.motor, "AUTO_STOP")]
        leases, commands, base = (self.up.seen[k] for k in ("/safety/motion_authorization", "/motion/cmd_authorized", "/base/status"))
        inhibited = [(t, d) for t, d in self.decisions("motor_nano_driver") if d["decision"] == "inhibited"]
        out: dict[str, list[dict[str, Any]]] = {}
        criteria = timing.Criteria()
        for k, x in enumerate(self.trials):
            t0 = x["event"]
            k0 = x["window"]
            start = self.windows[k0]["start"]
            end = self.windows[k0 + 1]["start"] if k0 + 1 < len(self.windows) else math.inf
            since = lambda t: None if t is None else t - t0                                         # noqa: E731

            def ended(samples) -> float | None:
                """The first inactive sample after the last active one of this window, and after the event. A zero from before the motion
                began does not count: the last sample of a slow producer may be older than the grant."""
                rows = [(t, active) for t, active in samples if start <= t < end]
                last = max((t for t, active in rows if active), default=start)
                return next((since(t) for t, active in rows if not active and t > last and t >= t0), None)
            wheels = [(t, y != (0, 0)) for t, c, y in trace if c == "m"]
            r = {"trial": k, "event_time": t0, "limit": x["limit"],
                 "revocation_published": ended((stamp_s(m.header), m.source.value != NONE) for _, m in leases),
                 "arbiter_lease_expired": ended((stamp_s(m.header), m.lease_present) for _, m in commands),
                 "arbiter_zero_published": ended((stamp_s(m.header), (m.linear_velocity, m.angular_velocity) != (0.0, 0.0)) for _, m in commands),
                 "driver_inhibited": next((since(t) for t, d in inhibited if t0 <= t < end), None),
                 "driver_inhibited_reported": ended((t, m.driver_state == m.STATE_ACTIVE) for t, m in base),
                 "last_nonzero_executed": max((since(t) for t, active in wheels if active and t0 <= t < end), default=0.0),
                 "zero_executed": ended(wheels)}
            z = r["zero_executed"]
            r["zero_ok_delivered"] = None if z is None else next(
                (since(d) for t, d, q, a in got if q == "m 0 0" and a == "OK" and t >= t0 + z - 1e-3), None)
            # `no_zero`: this driver sends none; a zero in the window is the next process's, after the auto-stop.
            until = t0 + (r["last_nonzero_executed"] if z is None or x.get("no_zero") else z) + 1e-3
            last = max((t for t, c, _ in trace if c == "m" and t <= until), default=t0)
            stop, after = timing.auto_stop(trace, stops, last, end)
            r["firmware_auto_stop"], r["auto_stop_after_last_m"] = since(stop), after
            still = timing.stationary(rows, t0 + (z if z is not None else r["last_nonzero_executed"]), end)
            r["first_stationary_sample"], r["second_stationary_sample"] = map(since, still)
            r.update(self.confirmed(t0, end, x.get("held_up", False)))
            out.setdefault(x["kind"], []).append(r)
            if not x.get("no_zero"):
                assert z is not None, (x, r)
                bound = x["limit"] + x.get("path", STOP_BOUND)
                assert z <= bound + allowance, (x, r, bound)
            for name, (stage, bound) in x.get("criterion", {}).items():
                criteria.add(name, stage, bound, r[stage], allowance, f"{self.run_dir.name}/chain.json trial {k}, event {t0:.4f}",
                             0.0 if stage == "auto_stop_after_last_m" else timing.ACROSS)
        self.record(criteria, {"trials": out})
        self.evidence.set(timing_s=json.dumps({k: [None if r["zero_executed"] is None else round(r["zero_executed"], 4) for r in v] for k, v in out.items()}, sort_keys=True))
        return out

    def record(self, criteria: timing.Criteria, more: dict[str, Any]) -> None:
        self.evidence.set(**criteria.properties())
        (self.run_dir / "timing.json").write_text(json.dumps({**more, "criteria": criteria.report(), "uncertainty": timing.UNCERTAINTY}, indent=1))


__all__ = ["Chain", "Upstream", "MANUAL", "NAVIGATION", "NONE", "HOST", "PEER", "CYCLE", "SUPERVISOR_CYCLE", "LATENCY", "REPLY", "STOP_BOUND", "wait_for"]
