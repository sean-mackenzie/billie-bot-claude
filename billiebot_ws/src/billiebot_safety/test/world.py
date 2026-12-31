"""Test double of everything the supervisor listens to: a controlled clock and one method per producer. Values are written
out here (SW §23.4, §26.7); they are not read from the package. `eligible` stands in for the qualification record only."""

import inspect
from types import SimpleNamespace

from billiebot_base.authorization import ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, Envelope
from billiebot_interfaces import msg
from billiebot_safety import supervisor_core as core
from billiebot_safety.compatibility import Compatibility, Identity
from billiebot_safety.eligibility import Eligibility
from billiebot_safety.latches import LatchStore
from billiebot_safety.settings import SafetyConfiguration

HOST, PEER = "jetson", "pi"
TIMING = dict(command_freshness=0.25, renewal=0.10, validity=0.30, heartbeat=2.0, base_status_age=0.5, sensor_status_age=3.0, power_status_age=2.0,
              power_measurement_age=1.0, mission_status_age=3.0, node_status_age=3.0, scan_age=0.5, dog_state_age=1.0, estimator_age=0.2,
              pi_link_age=3.0, publisher_period=1.0, stop_confirmation=3.0, still_cpf=1.0, uncommanded_cpf=3.0, clock_offset=0.02)
SPACE = dict(near_dog_radius=2.0, hold_enter=0.6, hold_release=0.9, hold_release_time=3.0, pose_age=2.0, sigma_xy=0.15, sigma_yaw=0.15)
ENVELOPES = {ENV_NORMAL: Envelope(ENV_NORMAL, 0.20, 0.8, 0.25, 0.5, 1.5), ENV_NEAR_DOG: Envelope(ENV_NEAR_DOG, 0.10, 0.5, 0.25, 0.5, 1.5),
             ENV_MANUAL: Envelope(ENV_MANUAL, 0.15, 0.6, 0.25, 0.5, 1.5)}
SQUARE = ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))
NAV, MAN = 1, 2
GW, MM = "operator_gateway", "mission_manager"
OWN = Identity("5.0.0", "d" * 64, "a" * 64, "b" * 64, "c" * 64, "MOCK")
MOCK = msg.DataSource(value=3)
#: producer -> period [s] at which the world publishes it
PERIODS = dict(heartbeat=0.5, base=1 / 30, sensor=1.0, power=0.2, mission=0.5, nodes=1.0, peer=1.0, scan=0.1, dog=0.2, ekf=1 / 30,
               pose=0.5, transform=0.05, location=0.5, costmaps=0.5, graph=0.1, output=1 / 30)


def configuration(**kw):
    base = dict(configuration_sha=OWN.configuration, shared_sha=OWN.shared, motion_sha=OWN.motion, data_source="MOCK", timing=TIMING, space=SPACE,
                envelopes=ENVELOPES, footprint=SQUARE, eligibility=Eligibility({NAV: (), MAN: ()}, None, ("map-1",), "test"),
                power_calibration=(), override_expires=None, qualification={})
    return SafetyConfiguration(**{**base, **kw})


class World:
    def __init__(self, tmp_path, cfg=None, t=1000.0, fresh_store=True, compat=None):
        self.t, self.wall0, self.dir = t, 1.8e9 - t, tmp_path
        self.cfg = cfg or configuration()
        self.compat = compat or Compatibility(OWN, HOST, PEER)
        if fresh_store and not (tmp_path / "safety_latches.json").exists():
            from billiebot_safety.latches import State
            LatchStore(tmp_path).save(State({}, 5))
        self.n = self.statuses = 0
        self.silent, self.due = set(), dict.fromkeys(PERIODS, 0.0)
        self.over = {k: {} for k in PERIODS}          # producer -> fields that replace the healthy ones
        self.positions = []
        self.driver = "driver-1"
        self.arbiter, self.monitor, self.power_n = "arbiter-1", "monitor-1", 0
        self.sensor_driver, self.sensor_n = "sensor-1", 0
        self.command_publishers, self.lease_publishers = ["gid-1"], 1
        self.leases = []
        self.start()

    def start(self):
        self.ids = iter(f"session-{i}" for i in range(1, 99))
        self.s = core.Supervisor(self.cfg, self.compat, LatchStore(self.dir), self.t, lambda: self.wall0 + self.t, lambda: next(self.ids))

    def stamp(self, m, t=None):
        ns = round((self.wall0 + (self.t if t is None else t)) * 1e9)
        m.header.stamp.sec, m.header.stamp.nanosec = divmod(ns, 10**9)
        return m

    # ---------------------------------------------------------------------------- producers
    def fields(self, m, name):
        for k, v in self.over[name].items():
            target, *rest = k.split("__")
            o = m
            while rest:
                o, target = getattr(o, target), rest.pop(0)
            setattr(o, target, v)
        return m

    def heartbeat(self):
        self.n += 1
        sid = self.s.session.sid if self.s.session else ""
        self.s.on_heartbeat(self.fields(msg.OperatorHeartbeat(session_id=sid, heartbeat_sequence=self.n), "heartbeat"), self.t)

    def base(self):
        self.statuses += 1
        m = msg.BaseStatus(instance_id=self.driver, status_sequence=self.statuses, driver_state=core.B_INHIBITED, measured_valid=True, measurement_age=0.01,
                           measured_cpf=[0.0, 0.0])
        m.role_verification.value = 2
        if self.s.authorized:
            m.driver_state, m.command_accepted = core.B_ACTIVE, True
        else:
            m.zero_command = 3
        m = self.fields(m, "base")
        age = m.measurement_age if m.measurement_age >= 0.0 else 0.01                 # the stamp is the time of that sample
        self.s.on_base_status(self.stamp(m, self.t - age), self.t)

    def sensor(self):
        self.sensor_n += 1
        m = msg.SensorNanoStatus(link_state=3, instance_id=self.sensor_driver, status_sequence=self.sensor_n, stream_generation=1)
        m.role_verification.value = 2
        self.s.on_sensor_status(self.fields(self.stamp(m), "sensor"), self.t)

    def power(self):
        """A new measurement, 0.1 s old, with every status."""
        self.power_n += 1
        m = msg.PowerStatus(validity=1, calibration_basis=1, calibrated=True, policy_established=True, history_established=True, policy_state=1,
                            measurement_age=0.1, filtered_voltage=11.8, instance_id=self.monitor, status_sequence=self.power_n, measurement_known=True,
                            measurement_instance="sensor-1", measurement_generation=1, measurement_sequence=self.power_n)
        m = self.fields(m, "power")
        self.s.on_power(self.stamp(m, self.t - (m.measurement_age if m.measurement_age >= 0.0 else 0.1)), self.t)

    def mission(self):
        m = msg.MissionStatusV2(mission_active=self.s._session_seen, mission_id="mission-1", map_identity="map-1", foreign_goal=1)
        self.s.on_mission_status(self.fields(self.stamp(m), "mission"), self.t)

    def node(self, name, host=HOST, state=1, instance=None, **kw):
        m = msg.NodeStatus(node_name=name, host=host, instance_id=instance or f"{name}-1", state=state, configuration_loaded=True, data_source=MOCK,
                           configuration_identity=OWN.configuration if host == HOST else "e" * 64, motion_configuration_identity=OWN.motion)
        for k, v in kw.items():
            setattr(m, k, v)
        self.s.on_node_status(self.stamp(m), self.t)

    def nodes(self):
        for name in ("motor_nano_driver", "sensor_nano_driver", "motion_arbiter", core.DETECTOR, *core.NAVIGATION_SERVERS):
            if name not in self.over["nodes"].get("absent", ()):
                self.node(name, state=self.over["nodes"].get(name, 1), instance=self.arbiter if name == "motion_arbiter" else None)

    def peer(self):
        self.node("thermal_camera", host=PEER)

    def identity(self, host=HOST, **kw):
        m = msg.RuntimeIdentity(host=host, data_source=MOCK)
        m.interface_version.version, m.interface_version.definitions_sha256 = OWN.interface_version, OWN.interface_digest
        values = dict(shared=OWN.shared, motion=OWN.motion, configuration=OWN.configuration if host == HOST else "e" * 64)
        for k, name in (("shared", "shared_configuration_identity"), ("motion", "motion_configuration_identity"), ("configuration", "configuration_identity")):
            v = kw.get(k, values[k])
            setattr(m, name, msg.IdentityElement(status=1 if v else 0, value=v))
        m.interface_version.version = kw.get("version", OWN.interface_version)
        m.interface_version.definitions_sha256 = kw.get("digest", OWN.interface_digest)
        m.data_source.value = kw.get("source", 3)
        self.s.on_runtime_identity(m, self.t)

    def scan(self):
        o = self.over["scan"]
        self.s.on_scan(round(self.t * 1e9), o.get("usable", True), self.t, o.get("latency", 0.02))

    def dog(self):
        m = msg.DogStateV2(presence=2)
        m.presence_time.valid, m.presence_time.age = True, 0.1
        self.s.on_dog_state(self.fields(self.stamp(m), "dog"), self.t, self.positions)

    def ekf(self):
        self.s.on_estimator(self.stamp(SimpleNamespace(header=msg.NodeStatus().header)), self.t, self.over["ekf"].get("latency", 0.01))

    def pose(self):
        cov = [0.0] * 36
        cov[0] = cov[7] = cov[35] = 0.01
        for i, v in self.over["pose"].get("cov", {}).items():
            cov[i] = v
        m = SimpleNamespace(header=msg.NodeStatus().header, pose=SimpleNamespace(covariance=cov))
        self.s.on_pose(self.stamp(m), self.t, self.over["pose"].get("latency", 0.05))

    def transform(self):
        self.s.on_transform(round(self.t * 1e9), self.t, self.over["transform"].get("latency", 0.02))

    def location(self):
        m = msg.LocalizationContext(host=HOST, instance_id="l", map_loaded=True, map_identity="map-1", initial_pose_confirmed=True,
                                    confirmed_session_id=self.s.session.sid if self.s.session else "")
        self.s.on_localization(self.fields(self.stamp(m), "location"), self.t)

    def costmaps(self):
        m = msg.CostmapStatus(host=HOST, instance_id="c", local_current=True, global_current=True, local_update_age=0.1, global_update_age=0.5)
        self.s.on_costmaps(self.fields(self.stamp(m), "costmaps"), self.t)

    def graph(self):
        self.s.on_graph(self.command_publishers, self.lease_publishers, self.t)

    def output(self):
        self.s.on_command(self.stamp(msg.MotionCommand()), self.t)

    # --------------------------------------------------------------------------------- time
    def run(self, seconds, dt=0.01):
        """Time passes; producers publish at their periods, and the supervisor renews every 0.1 s."""
        end = self.t + seconds
        while self.t < end - 1e-9:
            self.t = round(self.t + dt, 6)
            for name, period in PERIODS.items():
                if name not in self.silent and self.t >= self.due[name] - 1e-9:
                    self.due[name] = self.t + period
                    getattr(self, name)()
            if self.t >= getattr(self, "_renew", 0.0) - 1e-9:
                self._renew = self.t + 0.1
                self.s.step(self.t)
                self.leases.append((self.t, self.s.lease()))
                self.s.save()
        return self

    def ready(self):
        """Every condition holds and a session is open; nothing has been requested."""
        self.identity(HOST)
        self.identity(PEER)
        self.run(1.2)
        assert self.s.mode == core.MONITORING, (core.MODE_NAMES[self.s.mode], self.s.state.latches)
        ok, self.sid, why = self.s.open_session(GW, "click", self.t)
        assert ok, why
        return self.run(1.2)

    def request(self, source=NAV, mission=None, **kw):
        kw = {"caller": MM if source == NAV else GW, "sid": self.sid, **kw}
        return self.s.request_motion(kw["caller"], source, kw["sid"], ("mission-1" if source == NAV else "") if mission is None else mission, *self.now())

    def now(self):
        """The time arguments of request_motion: also its clock, in the revisions that ask for one (INC4B2-F02)."""
        asks = "clock" in inspect.signature(core.Supervisor.request_motion).parameters
        return (self.t, lambda: self.t) if asks else (self.t,)

    def moving(self, source=NAV):
        self.ready()
        ok, why = self.request(source)
        assert ok, why
        self.run(0.5)
        assert self.s.authorized and self.s.lease().grants_motion()
        return self

    def failed(self, source=NAV, request=False):
        return {c.cid for c in self.s.conditions(source, self.t, request) if not c.met}


def lost_after(w, what, limit):
    """Silences a producer right after it published; returns the time until authority ends, seen at the 0.1 s cycle."""
    w.due[what] = w.t
    w.run(0.01)
    w.silent.add(what)
    t0 = w.t
    while w.s.authorized and w.t < t0 + limit + 1.0:
        w.run(0.01)
    return w.t - t0


