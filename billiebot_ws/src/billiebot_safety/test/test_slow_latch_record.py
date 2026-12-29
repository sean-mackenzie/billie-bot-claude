"""E1: writing the latch record takes time, and nothing is granted on what was true before (INC4B2-F02; SW §23.4, §23.7; V2-SAF-010,
-015; #88).

The production node on a controlled clock (`Node` of test_decision_time.py), with its services, decisions and publications. The
record is written for real; `Disk` then lets time pass, or fails. Behind the supervisor stand both receivers of its leases, the arbiter
and the driver's gate, and the driver itself on a scripted port, so that a grant that should not have been is seen on the wire."""

import pytest

from bench import B, put
from billiebot_interfaces import msg
from billiebot_safety import supervisor_core as core
from billiebot_safety.arbiter_core import Arbiter, ArbiterConfiguration
from billiebot_safety.latches import LatchStore, StoreError
from billiebot_safety.spaced import RETRY
from test_decision_time import BOTH, Node
from test_stop_confirmation import fakes
from world import ENVELOPES, GW, HOST, MAN, MM, NAV, World, configuration

CYCLE = 1 / 30


class Disk:
    """The store of the supervisor. Per write one of: a delay [s]; "refused" (nothing written); "unsure" (written, then the error of the
    directory's flush); "crash" (written, and the process ends). Afterwards it is fast."""

    def __init__(self, w, *plan):
        self.w, self.real, self.plan, self.writes = w, w.s.store, list(plan), []
        self.before = lambda: None

    def load(self):
        return self.real.load()

    def save(self, state):
        self.before()
        step = self.plan.pop(0) if self.plan else 0.0
        self.writes.append((self.w.t, state.authority))
        if step == "refused":
            raise StoreError("latch record not written: test")
        self.real.save(state)
        if step == "unsure":
            raise StoreError("latch record not written: test, after the rename")
        if step == "crash":
            raise SystemExit("killed")
        self.w.t = round(self.w.t + step, 6)

    def record(self):
        return LatchStore(self.w.dir).load()[0]


class Behind:
    """Arbiter, driver gate and driver, fed with what the node published, in time order. The driver has a clock of its own."""

    def __init__(self, w, n, source):
        self.w, self.n, self.source, self.taken, self.sent = w, n, source, 0, 0
        self.a = Arbiter(ArbiterConfiguration(0.25, 0.30, 3.0, ENVELOPES, B, HOST))
        self.f = fakes()
        self.rig = self.f.Rig()
        self.rig.ready()

    def ns(self):
        return round((self.w.wall0 + self.w.t) * 1e9)

    def cycle(self):
        """Leases that are out, an operator's or the pipeline's command, the arbiter's output, one cycle of the driver."""
        w, s = self.w, self.w.s
        for lease in self.n.leases[self.taken:]:
            self.a.on_lease(lease, w.t, self.ns())
            self.rig.gate.on_lease(lease, self.rig.clock.t)
        self.taken = len(self.n.leases)
        w.t = round(w.t + 0.001, 6)                          # a command from after the lease, not from its very instant
        if self.source == MAN:
            m = msg.ManualCommand(session_id=w.sid, lease_epoch=s.epoch, interruption=s.interruption, linear_velocity=0.1)
            put(m.header.stamp, self.ns())
            self.a.on_manual(m, self.ns(), w.t, self.ns())
        else:
            m = msg.NavigationCommandContext(host=HOST, instance_id="nav", mission_id="mission-1", lease_epoch=s.epoch,
                                             interruption=s.interruption, output_bound=True)
            put(m.header.stamp, self.ns() - 10**6)
            put(m.output_valid_from, 1)
            self.a.on_context(m, w.t)
            w.t = round(w.t + 0.001, 6)                      # and after the context
            self.a.on_navigation(0.1, 0.0, self.ns(), w.t, self.ns())
        o = self.a.cycle(w.t, self.ns())
        self.sent += 1
        self.rig.gate.on_command(self.f.Command(o.v, o.w, o.lease.source if o.lease else 0, o.lease is not None, o.lease.epoch if o.lease else 0,
                                                o.lease.sequence if o.lease else 0, o.envelope, o.input is not None, o.input_age, self.sent),
                                 self.rig.clock.t)
        self.rig.cycle()
        return o

    def targets(self):
        return [(a, b) for _, c, a, b in self.rig.port.executed if c == b"m" and (a, b) != (0, 0)]


def renew(n):
    """The renewal timer, without the node status it also publishes."""
    n._evaluate()
    n._after(renew=True)


def waiting(tmp_path, monkeypatch, source, age, cfg=None, **over):
    """MONITORING, everything in order; the last heartbeat is `age` old, every other producer has just published."""
    w = World(tmp_path, cfg).ready()
    n = Node(w, monkeypatch)
    n.behind = Behind(w, n, source)
    w._renew = w.t + 100.0                                   # from here on only the node evaluates and publishes
    for _ in range(3):
        renew(n)
        n.behind.cycle()
    w.silent.add("heartbeat")
    n.heartbeat()
    t0 = w.t
    while w.t < t0 + age - 1e-9:
        w.run(min(0.05, t0 + age - w.t), dt=0.01)
        n.tick()
        n.receipts.tick(w.t)
    w.t = round(t0 + age, 6)
    for name in ("base", "scan", "dog", "ekf", "pose", "location", "costmaps", "graph", "output", "power", "sensor", "mission"):
        getattr(w, name)()
    n.tick()
    assert w.s.mode == core.MONITORING and not w.failed(source, request=True)
    n.leases.clear()
    n.behind.taken = 0
    n.t0 = t0
    return w, n


def request(w, n, source):
    return n.call("/safety/request_motion", caller=MM if source == NAV else GW, source=msg.MotionSource(value=source), session_id=w.sid,
                  mission_id="mission-1" if source == NAV else "")


def refused(w, n, a, *why, latches=()):
    """The answer says so and why; no lease that went out grants anything; nothing moves at the driver; no trace but the reasons."""
    text = "; ".join(a.reasons)
    assert not a.accepted and a.epoch == 0 and all(x in text for x in why), text
    assert not w.s.authorized and set(w.s.state.latches) == set(latches)
    for _ in range(4):
        n.behind.cycle()
        w.t = round(w.t + CYCLE, 6)
        n.tick()
    renew(n)
    n.behind.cycle()
    assert all(x.source == 0 and x.validity == 0.0 for x in n.leases), n.leases
    assert n.behind.targets() == []
    return text


# ---------------------------------------------------------------------------------------------- the finding itself
@BOTH
@pytest.mark.parametrize("delay, granted", [(0.0, True), (0.050, True), (0.120, False), (0.340, False)])
def test_the_heartbeat_limit_holds_after_the_record_is_written(tmp_path, monkeypatch, source, delay, granted):
    """INC4B2-F02, as reviewed: 1.95 s old at the request; 1.95, 2.00, 2.07 and 2.29 s after the write."""
    w, n = waiting(tmp_path, monkeypatch, source, 1.95)
    disk = w.s.store = Disk(w, delay)
    a = request(w, n, source)
    assert disk.writes[0][1] is True and w.t == pytest.approx(n.t0 + 1.95 + delay)
    if granted:
        assert a.accepted and a.epoch == w.s.epoch and not a.reasons
        assert [x.source for x in n.leases] == [source] and disk.record().authority
        for _ in range(3):
            n.behind.cycle()
        assert n.behind.targets()
    else:
        refused(w, n, a, "C1: operator heartbeat is", "request again")
        assert [x[1] for x in disk.writes] == [True, False] and not disk.record().authority
        assert w.s.mode == core.MONITORING


def test_localization_alone_can_expire_during_the_write(tmp_path, monkeypatch):
    """C10 with C1 healthy: the state estimate may be 0.20 s old. In the hosted run the grant ended 3 ms after it was given."""
    w, n = waiting(tmp_path, monkeypatch, NAV, 0.10)
    w.s.store = Disk(w, 0.340)
    text = refused(w, n, request(w, n, NAV), "C10: ")
    assert "C1:" not in text and "heartbeat" not in text


def test_the_same_delay_does_not_concern_manual_motion(tmp_path, monkeypatch):
    w, n = waiting(tmp_path, monkeypatch, MAN, 0.10)
    w.s.store = Disk(w, 0.340)
    assert request(w, n, MAN).accepted and [x.source for x in n.leases] == [MAN]


@pytest.mark.parametrize("delay, cid", [(0.51, "C3"), (0.51, "C4"), (0.51, "C11"), (1.05, "C12"), (1.05, "C8"), (2.05, "C5"), (3.1, "C9"), (3.1, "C14")])
def test_every_condition_with_an_age_is_judged_after_the_write(tmp_path, monkeypatch, delay, cid):
    w, n = waiting(tmp_path, monkeypatch, NAV, 0.10)
    w.s.store = Disk(w, delay)
    refused(w, n, request(w, n, NAV), f"{cid}: ")


@BOTH
def test_a_temporary_override_that_expires_during_the_write(tmp_path, monkeypatch, source):
    cfg = configuration()
    w, n = waiting(tmp_path, monkeypatch, source, 0.10, cfg)
    object.__setattr__(cfg, "override_expires", w.wall0 + w.t + 0.05)
    w.s.store = Disk(w, 0.10)
    refused(w, n, request(w, n, source), "C7: a motion-relevant temporary override has expired")


@pytest.mark.parametrize("change, why", [("hold", "proximity hold"), ("session", "session"), ("mission", "C9"), ("latch", "C2")])
def test_what_changed_otherwise_is_found_as_well(tmp_path, monkeypatch, change, why):
    """The production process does nothing else during the write. Should that ever change, the second judgement covers it."""
    w, n = waiting(tmp_path, monkeypatch, NAV, 0.10)
    disk = w.s.store = Disk(w, 0.0)

    def during():
        disk.before = lambda: None
        if change == "hold":
            w.positions = [(0.4, 0.0, 0.0)]
            w.dog()
        elif change == "session":
            w.s.session = None
        elif change == "mission":
            w.over["mission"] = {"mission_id": "mission-2"}
            w.t = round(w.t + 0.001, 6)
            w.mission()
        else:
            w.s.latch(w.t, core.FLT_STOP, "test")
    disk.before = during
    refused(w, n, request(w, n, NAV), why, latches=(core.FLT_STOP,) if change == "latch" else ())


# ----------------------------------------------------------------------------------------------- after a refusal
@BOTH
def test_nothing_resumes_and_a_new_request_is_granted(tmp_path, monkeypatch, source):
    w, n = waiting(tmp_path, monkeypatch, source, 1.95)
    w.s.store = Disk(w, 0.120)
    refused(w, n, request(w, n, source), "C1")
    w.silent.clear()
    n.heartbeat()
    for _ in range(20):
        w.run(0.05)
        n.heartbeat()
        n.tick()
    renew(n)
    assert not w.s.authorized and all(x.source == 0 for x in n.leases)
    a = request(w, n, source)
    assert a.accepted and n.leases[-1].source == source


# -------------------------------------------------------------------------------- failures, and a process that ends
@BOTH
@pytest.mark.parametrize("how, on_disk", [("refused", False), ("unsure", True)])
def test_a_write_that_fails_grants_nothing(tmp_path, monkeypatch, source, how, on_disk):
    """`unsure`: the record may be on the disk although the write failed. It is corrected by the next write; a process that ends
    before that leaves a successor that latches."""
    w, n = waiting(tmp_path, monkeypatch, source, 0.10)
    disk = w.s.store = Disk(w, how, "refused")
    a = request(w, n, source)
    assert not a.accepted and "latch record not written" in a.reasons[0] and [x.source for x in n.leases] == [0] * len(n.leases)
    assert disk.record().authority == on_disk
    successor = World(tmp_path, t=w.t, fresh_store=False)
    assert (core.FLT_SUP_RESTART in successor.s.state.latches) == on_disk and not successor.s.authorized


def test_a_withdrawal_of_the_record_that_fails_is_repeated_until_it_is_written(tmp_path, monkeypatch):
    w, n = waiting(tmp_path, monkeypatch, MAN, 1.95)
    disk = w.s.store = Disk(w, 0.120, "refused", "refused")
    a = request(w, n, MAN)
    assert not a.accepted and disk.record().authority and w.s.store_problem
    n.tick()
    assert disk.record().authority and not w.s.authorized
    n.tick()
    assert disk.record().authority                           # the next attempt waits (INC-5); until then a successor assumes the worst
    for _ in range(2):                                       # one more is refused
        w.t += RETRY + 0.01
        n.tick()
    assert not disk.record().authority and not w.s.store_problem and not w.s.state.latches
    assert all(x.source == 0 for x in n.leases)


@pytest.mark.parametrize("when", ["after the write that announces the grant", "before a late refusal is on record", "while motion is authorized"])
def test_a_successor_assumes_the_worst_of_a_record_it_cannot_judge(tmp_path, monkeypatch, when):
    w, n = waiting(tmp_path, monkeypatch, MAN, 1.95 if when.startswith("before") else 0.1)
    w.s.store = Disk(w, *{"after": ("crash",), "before": (0.120, "refused"), "while": ()}[when.split()[0]])
    if when.startswith("after"):
        with pytest.raises(SystemExit):
            request(w, n, MAN)
        assert not n.leases
    else:
        assert request(w, n, MAN).accepted == when.startswith("while")
    s = World(tmp_path, t=w.t, fresh_store=False).s
    assert set(s.state.latches) == {core.FLT_SUP_RESTART} and s.mode == core.FAULT_LATCHED and not s.lease().grants_motion()


def test_a_successor_after_a_refusal_on_record_has_nothing_to_latch(tmp_path, monkeypatch):
    w, n = waiting(tmp_path, monkeypatch, MAN, 1.95)
    w.s.store = Disk(w, 0.120)
    refused(w, n, request(w, n, MAN), "C1")
    assert not World(tmp_path, t=w.t, fresh_store=False).s.state.latches


# ----------------------------------------------------------------------------------- order, and the other ways to a lease
@BOTH
def test_a_revocation_is_published_before_anything_is_written(tmp_path, monkeypatch, source):
    w, n = waiting(tmp_path, monkeypatch, source, 0.10)
    assert request(w, n, source).accepted
    n.leases.clear()
    disk, seen = Disk(w, 0.340), []
    w.s.store = disk
    disk.before = lambda: seen.append([x.source for x in n.leases])
    n.call("/safety/stop", caller=GW, reason="test")
    assert seen == [[0]]


@pytest.mark.parametrize("change", ["nearer", "farther"])
def test_a_callback_after_a_pause_does_not_renew_on_old_evidence(tmp_path, monkeypatch, change):
    """The same pattern without a request: the process stood still for 0.25 s, and the first thing it looks at is a dog position that
    changes the envelope. That publishes a lease at once, and the state estimate may only be 0.20 s old."""
    w, n = waiting(tmp_path, monkeypatch, NAV, 0.10)
    w.positions = [] if change == "nearer" else [(1.0, 0.0, 0.0)]
    w.dog()
    assert request(w, n, NAV).accepted
    n.leases.clear()
    w.t = round(w.t + 0.25, 6)
    w.positions = [(1.0, 0.0, 0.0)] if change == "nearer" else []
    m = w.stamp(msg.DogStateV2(presence=2))
    m.presence_time.valid = True
    n._positions = lambda _: w.positions
    if change == "farther":
        w.t = round(w.t + 0.90, 6)                           # the near position itself expires after 1.0 s
    n.topics["/dog/state"](m)
    assert [x.source for x in n.leases][:1] in ([0], []) and all(x.source == 0 for x in n.leases)
    n.tick()
    assert not w.s.authorized and ("CND-LOC" in w.s.stop.cause or change == "farther")      # by then everything else is old as well


def test_authority_that_ends_before_its_first_lease_is_no_success(tmp_path, monkeypatch):
    """The process is suspended directly after the grant was decided. The answer is given after the first lease, and agrees with it."""
    w, n = waiting(tmp_path, monkeypatch, MAN, 1.95)
    select = w.s._select

    def suspended(t):
        select(t)
        if w.s.authorized and not n.leases:
            w.t = round(w.t + 0.120, 6)
    w.s._select = suspended
    a = request(w, n, MAN)
    assert not a.accepted and a.epoch == 0 and "heartbeat" in "; ".join(a.reasons)
    assert n.leases and all(x.source == 0 for x in n.leases)
