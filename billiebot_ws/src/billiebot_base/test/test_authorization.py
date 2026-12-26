"""E1: the driver's lease and command checks (SW §23.3; SVO-MOB-009, -010, SAF-005; IG-006; #71).

One working control, then one condition changed at a time.
"""

import math
from dataclasses import replace

import pytest

from billiebot_base import authorization as az
from fakes import MANUAL, NEAR_DOG, NONE, NORMAL, ZERO, Clock, Supervisor

NAV, MAN = az.SOURCE_NAVIGATION, az.SOURCE_MANUAL


@pytest.fixture
def s():
    clock = Clock()
    return Supervisor(az.AuthorizationGate(0.25, 0.30), clock)


def granted(s, **kw):
    s.standby()
    s.lease(**kw)
    return s


def permitted(s) -> bool:
    return s.gate.evaluate(s.clock.t).permitted


def reasons(s) -> str:
    return "; ".join(s.gate.evaluate(s.clock.t).reasons)


# --------------------------------------------------------------------------------------- control
@pytest.mark.parametrize("source, envelope", [(NAV, NORMAL), (NAV, NEAR_DOG), (NAV, ZERO), (MAN, MANUAL), (MAN, NEAR_DOG),
                                              (MAN, ZERO)])
def test_control_each_permitted_source_and_envelope(s, source, envelope):
    granted(s, source=source, envelope=envelope)
    v = 0.0 if envelope is ZERO else 0.1
    s.command(v, source=source, envelope=envelope)
    d = s.gate.evaluate(s.clock.t)
    assert d.permitted and d.reasons == () and (d.v, d.envelope) == (v, envelope)
    assert d.lease_valid and (d.lease_epoch, d.lease_sequence) == (7, 2)


def test_nothing_received_is_not_permitted(s):
    d = s.gate.evaluate(s.clock.t)
    assert not d.permitted and not d.lease_valid and len(d.reasons) == 2


# ---------------------------------------------------------------------------------------- timing
def test_exact_command_boundary(s):
    granted(s)
    s.command()
    t0 = s.clock.t
    for dt, ok in ((0.2499, True), (0.25, False)):
        s.clock.t = t0 + 0.2
        s.lease()                                               # the lease stays valid
        s.clock.t = t0 + dt
        assert permitted(s) is ok, dt
    assert "stale" in reasons(s)


def test_exact_lease_boundary_and_no_resurrection(s):
    granted(s)
    t0 = s.clock.t
    for dt, ok in ((0.2999, True), (0.30, False)):
        s.clock.t = t0 + dt - 0.001
        if ok:
            s.command()
        s.clock.t = t0 + dt
        assert permitted(s) is ok, dt
    s.lease()                                                   # authority returns; the old command does not
    assert not permitted(s) and "since authority was lost" in reasons(s)
    s.command()
    assert permitted(s)


def test_validity_is_the_smaller_of_message_and_configuration(s):
    granted(s, validity=5.0)
    s.clock.t += 0.29
    s.command()
    assert permitted(s)
    s.clock.t += 0.01
    assert not permitted(s)
    s.lease(validity=0.1)
    s.command()
    s.clock.t += 0.1
    assert not permitted(s)


def test_the_command_expires_with_the_lease_it_was_issued_under(s):
    """Fresh command, fresh lease, but the command names a lease that ended."""
    granted(s)
    old = s.seq
    s.clock.t += 0.2
    s.lease()
    s.clock.t += 0.1                                            # the first lease is 0.30 s old, the second 0.10 s
    s.command(sequence=old)
    assert not permitted(s) and "issued under has expired" in reasons(s)
    s.command()
    assert permitted(s)


def test_missing_timing_configuration_blocks():
    for args in ((None, 0.3), (0.25, None)):
        clock = Clock()
        s = granted(Supervisor(az.AuthorizationGate(*args), clock))
        s.command()
        assert not permitted(s) and "not established" in reasons(s)


# --------------------------------------------------------------------------------- lease content
@pytest.mark.parametrize("change", [
    dict(source=3), dict(validity=-0.1), dict(validity=math.nan), dict(validity=math.inf), dict(session_id=""),
    dict(mission_id=""), dict(envelope=MANUAL), dict(envelope=replace(NORMAL, envelope_id=9)),
    dict(envelope=replace(NORMAL, linear=-0.1)), dict(envelope=replace(NORMAL, wheel=math.nan)),
    dict(envelope=replace(NORMAL, angular=math.inf)), dict(envelope=replace(ZERO, linear=0.1))])
def test_a_malformed_lease_withdraws_authority(s, change):
    granted(s)
    s.command()
    assert permitted(s)
    s.lease(**change)
    assert not permitted(s) and s.gate.counters.malformed_leases == 1
    s.lease()                                                   # still armed: the supervisor's next valid lease counts
    s.command()
    assert permitted(s)


@pytest.mark.parametrize("change", [dict(mission_id="m1"), dict(envelope=NORMAL), dict(session_id="")])
def test_manual_lease_content(s, change):
    granted(s, source=MAN, envelope=MANUAL)
    s.command(source=MAN, envelope=MANUAL)
    assert permitted(s)
    s.lease(source=MAN, **{"envelope": MANUAL, **change})
    assert not permitted(s)


@pytest.mark.parametrize("change", [dict(source=0, session_id="", mission_id=""), dict(validity=0.0), dict(envelope=NONE)])
def test_each_form_of_revocation(s, change):
    granted(s)
    s.command()
    s.lease(**change)
    assert not permitted(s) and s.gate.counters.revocations == 1 and "revoked" in reasons(s)


def test_stale_duplicate_and_reordered_leases_extend_nothing(s):
    granted(s)
    t0, first = s.clock.t, s.seq
    s.lease()
    for sequence in (first, first + 1, first - 1):              # older, equal, before the grant
        s.clock.t = t0 + 0.2
        s.gate.on_lease(az.Lease(7, sequence, NAV, 0.3, NORMAL, "s1", "m1"), s.clock.t)
    assert s.gate.counters.stale_leases == 3
    s.command()
    s.clock.t = t0 + 0.3
    assert not permitted(s)


def test_a_revocation_with_the_same_sequence_still_revokes(s):
    granted(s)
    s.command()
    s.gate.on_lease(az.Lease(7, s.seq, 0, 0.0, NONE), s.clock.t)
    assert not permitted(s)


# ----------------------------------------------------------------------- epochs and re-authorization
def test_a_running_grant_is_not_picked_up_at_start(s):
    for _ in range(5):
        s.lease()
        s.command()
        assert not permitted(s)
        s.clock.t += 0.1
    assert "new operator authorization" in reasons(s) and s.gate.counters.unarmed_leases == 5
    granted(s)
    s.command()
    assert permitted(s)


def test_a_new_epoch_needs_its_own_authorization_and_the_old_one_is_retired(s):
    granted(s)
    s.command()
    old_seq, s.epoch, s.seq = s.seq, 8, 0
    s.lease()
    s.command()
    assert not permitted(s)
    granted(s)
    s.command()
    assert permitted(s)
    s.gate.on_lease(az.Lease(7, old_seq + 50, NAV, 0.3, NORMAL, "s1", "m1"), s.clock.t)
    assert permitted(s) and s.gate.counters.stale_leases == 1
    assert s.gate.evaluate(s.clock.t).lease_epoch == 8


@pytest.mark.parametrize("change", [dict(session_id="s2"), dict(mission_id="m2")])
def test_a_change_of_context_drops_the_held_command(s, change):
    granted(s)
    s.command()
    s.lease(**change)
    assert not permitted(s)
    s.command()
    assert permitted(s)


def test_a_change_of_source_drops_the_held_command(s):
    granted(s)
    s.command()
    s.lease(source=MAN, envelope=MANUAL)
    assert not permitted(s)
    s.command()                                                 # still from navigation
    assert not permitted(s) and "source is not the lease's" in reasons(s)
    s.command(source=MAN, envelope=MANUAL)
    assert permitted(s)


# ------------------------------------------------------------------------------- command content
@pytest.mark.parametrize("change, why", [
    (dict(epoch=6), "another epoch"), (dict(source=MAN), "source is not the lease's"), (dict(sequence=99), "not received"),
    (dict(sequence=1), "not received"), (dict(envelope=NEAR_DOG), "not clamped"),
    (dict(lease_present=False), "malformed"), (dict(source=0), "malformed"), (dict(v=math.nan), "malformed"),
    (dict(w=math.inf), "malformed"), (dict(input_present=False), "malformed"), (dict(input_age=math.nan), "malformed"),
    (dict(input_age=-1.0), "malformed"), (dict(stamp_ns=0), "malformed"), (dict(source=7), "malformed"),
    (dict(envelope=replace(NORMAL, linear=math.nan)), "malformed")])
def test_each_mismatched_command_is_refused(s, change, why):
    granted(s)
    s.command()
    assert permitted(s)
    s.command(**change)
    assert not permitted(s) and why in reasons(s)


def test_duplicate_or_reordered_commands_refresh_nothing(s):
    granted(s)
    c = s.command(0.1)
    for _ in range(4):
        s.clock.t += 0.05
        s.lease()
        s.gate.on_command(replace(c, v=0.2, sequence=s.seq), s.clock.t)
    assert s.gate.counters.stale_commands == 4
    assert s.gate.evaluate(s.clock.t).v == 0.1                  # the held command, still timed from its receipt
    s.clock.t += 0.05
    assert not permitted(s) and "stale" in reasons(s)


def test_the_newest_lease_limits_the_held_command(s):
    granted(s)
    s.command(0.2)
    s.lease(envelope=NEAR_DOG)
    d = s.gate.evaluate(s.clock.t)
    assert d.permitted and d.envelope == NEAR_DOG               # the driver clamps to it


# ---------------------------------------------------------------------- hold and limits (INC3-F02)
HOLDS = [(NAV, NORMAL), (NAV, NEAR_DOG), (MAN, MANUAL), (MAN, NEAR_DOG)]


@pytest.mark.parametrize("source, envelope", HOLDS)
@pytest.mark.parametrize("released", HOLDS)
def test_a_hold_disqualifies_everything_before_its_release(s, source, envelope, released):
    granted(s, source=source, envelope=envelope)
    old = s.seq
    s.command(source=source, envelope=envelope)
    assert permitted(s)
    s.lease(source=source, envelope=ZERO)
    assert not permitted(s) and "held" in reasons(s) and s.gate.evaluate(s.clock.t).lease_valid
    s.command(0.1, source=source, envelope=ZERO)
    d = s.gate.evaluate(s.clock.t)
    assert d.permitted and (d.v, d.w) == (0.0, 0.0)
    held = s.seq
    s.lease(source=released[0], envelope=released[1])
    assert not permitted(s)
    for sequence, e in ((old, envelope), (held, envelope), (held, ZERO)):       # delivered after the release
        s.command(0.1, source=source, envelope=e, sequence=sequence)
        assert not permitted(s), (sequence, e)
    s.command(source=released[0], envelope=released[1])
    assert permitted(s)


def test_a_zero_command_is_authorized_during_the_hold_and_ends_with_it(s):
    granted(s)
    s.lease(envelope=ZERO)
    s.command(0.0, envelope=ZERO)
    s.lease(envelope=ZERO)                                      # a renewed hold is not a new one
    d = s.gate.evaluate(s.clock.t)
    assert d.permitted and (d.v, d.w) == (0.0, 0.0) and d.envelope == ZERO
    s.lease()
    assert not permitted(s) and "released" in reasons(s)


@pytest.mark.parametrize("late", [dict(envelope=ZERO), dict(source=0, validity=0.0, envelope=NONE, session_id="", mission_id="")])
def test_a_hold_or_revocation_overtaken_by_a_newer_lease_still_disqualifies(s, late):
    granted(s)
    s.command()
    old = s.seq
    s.seq += 1
    s.lease()                                                   # old + 2 arrives first
    assert permitted(s)
    s.seq = old
    s.lease(**late)                                             # old + 1
    assert not permitted(s) and "late" in reasons(s) and s.gate.counters.stale_leases == 1
    s.seq = old + 2
    s.command()                                                 # the newest lease itself stands
    assert permitted(s)


def test_a_hold_with_a_repeated_sequence_holds(s):
    granted(s)
    s.command()
    s.seq -= 1
    s.lease(envelope=ZERO)
    s.command()
    assert not permitted(s)
    s.lease()
    s.command()
    assert permitted(s)


def test_compatible_renewals_do_not_interrupt_motion(s):
    """30 Hz commands under 10 Hz leases, each command naming the lease before the newest one."""
    granted(s)
    s.command()
    issued = {s.seq: NORMAL}
    for i in range(60):
        previous = s.seq
        s.clock.t += 1 / 30
        if i % 3 == 0:
            e = (NORMAL, NEAR_DOG)[i // 15 % 2]
            s.lease(envelope=e)
            issued[s.seq] = e
        assert permitted(s), i
        s.command(sequence=previous, envelope=issued[previous])
        assert permitted(s), i


@pytest.mark.parametrize("field", ["linear", "angular", "wheel", "linear_acceleration", "angular_acceleration"])
def test_a_command_with_wider_limits_than_its_lease_is_refused(s, field):
    granted(s)
    s.command(envelope=replace(NORMAL, **{field: getattr(NORMAL, field) * 1.01}))
    assert not permitted(s) and "not clamped" in reasons(s)
    tighter = replace(NORMAL, **{field: getattr(NORMAL, field) * 0.5})
    s.command(envelope=tighter)
    d = s.gate.evaluate(s.clock.t)
    assert d.permitted and d.issued == tighter and d.envelope == NORMAL


def test_a_release_does_not_extend_an_expired_command_or_lease(s):
    granted(s)
    s.lease(envelope=ZERO)
    s.clock.t += 0.30                                           # the hold itself expired: the whole grant is gone
    assert not s.gate.evaluate(s.clock.t).lease_valid
    s.lease()
    s.command(sequence=s.seq - 1)
    assert not permitted(s)
    s.command()
    assert permitted(s)
    s.clock.t += 0.25
    s.lease()
    assert not permitted(s) and "stale" in reasons(s)


def test_a_second_publisher_acts_only_through_a_sample(s):
    """The gate keeps the last sample of the graph; evaluating it is not a query. Between samples a second publisher is
    not known, and what it sends is judged like any other message."""
    granted(s)
    s.command()
    s.gate.set_publishers(1, 1)
    assert permitted(s)                                         # a second publisher may exist by now
    s.gate.set_publishers(2, 1)                                 # the next sample
    assert not permitted(s)


# ------------------------------------------------------------------------------------ publishers
@pytest.mark.parametrize("command, lease", [(2, 1), (1, 2), (3, 3)])
def test_a_second_publisher_revokes_and_needs_a_new_authorization(s, command, lease):
    granted(s)
    s.command()
    s.gate.set_publishers(command, lease)
    assert not permitted(s) and az.FLT_PUBLISHER in reasons(s) and s.gate.counters.conflicts == 1
    s.lease()
    s.command()
    s.gate.set_publishers(1, 1)
    assert not permitted(s)
    s.lease()
    s.command()
    assert not permitted(s)                                     # the grant that was running does not resume
    granted(s)
    s.command()
    assert permitted(s)


def test_permanent_blocks_are_always_reported():
    s = granted(Supervisor(az.AuthorizationGate(0.25, 0.30, ("no accepted signs",)), Clock()))
    s.command()
    d = s.gate.evaluate(s.clock.t)
    assert not d.permitted and d.reasons == ("no accepted signs",) and d.lease_valid


# ----------------------------------------------------------- interruptions that were never received (OD-INC4-01)
def moving(s, **kw):
    """A command in force under a lease with interruption count 4."""
    s.lease(source=az.SOURCE_NONE, validity=0.0, envelope=NONE, session_id="", mission_id="", interruption=4)
    s.lease(interruption=4, **kw)
    s.command(0.1)
    assert permitted(s)
    return s


def test_a_missed_hold_disqualifies_the_command_from_before_it(s):
    """NORMAL 100, ZERO 101 (overwritten in the queue), NORMAL 102: only the count shows the hold."""
    moving(s)
    before = s.gate.evaluate(s.clock.t).interruptions
    s.seq += 1                                                       # the hold, never delivered
    s.lease(interruption=6)                                          # its begin and its end
    d = s.gate.evaluate(s.clock.t)
    assert not d.permitted and d.lease_valid and d.interruptions == before + 1 and s.gate.counters.missed_interruptions == 1
    s.command(0.1, sequence=s.seq - 2)                               # issued before the hold, delivered after it
    assert not permitted(s)
    s.command(0.1)
    assert permitted(s)


def test_a_missed_revocation_is_equivalent(s):
    moving(s)
    s.seq += 3
    s.lease(interruption=5)
    assert not permitted(s) and "not received" in reasons(s)


def test_a_command_that_overtook_the_lease_showing_the_interruption_is_dropped_too(s):
    """It could have been kept; the next one, a cycle later, is accepted."""
    moving(s)
    s.command(0.1, sequence=s.seq + 2)                               # issued under the lease after the hold
    s.seq += 1
    s.lease(interruption=6)
    assert not permitted(s)
    s.command(0.1)
    assert permitted(s)


def test_equal_counts_never_interrupt(s):
    moving(s)
    before = s.gate.evaluate(s.clock.t).interruptions
    for _ in range(30):
        s.clock.t += 0.1
        s.lease(interruption=4)
        s.command(0.1)
        assert permitted(s)
    assert s.gate.evaluate(s.clock.t).interruptions == before


def test_a_decreasing_count_is_malformed(s):
    moving(s)
    s.lease(interruption=3)
    assert not permitted(s) and "malformed" in reasons(s) and s.gate.counters.malformed_leases == 1
    s.lease(interruption=4)
    s.command(0.1)
    assert not permitted(s)                                          # a lease without authority must come first


def test_a_restarted_supervisor_starts_its_own_count(s):
    moving(s)
    s.epoch, s.seq = 8, 0
    s.lease(interruption=0)
    s.command(0.1)
    assert not permitted(s)
    s.lease(source=az.SOURCE_NONE, validity=0.0, envelope=NONE, session_id="", mission_id="", interruption=0)
    s.lease(interruption=0)
    s.command(0.1)
    assert permitted(s)


def test_an_own_fault_needs_a_lease_without_authority(s):
    moving(s)
    s.gate.interrupt("test fault")
    s.lease(interruption=4)
    s.command(0.1)
    assert not permitted(s)
    s.lease(source=az.SOURCE_NONE, validity=0.0, envelope=NONE, session_id="", mission_id="", interruption=5)
    s.lease(interruption=5)
    s.command(0.1)
    assert permitted(s)


def test_the_view_for_a_command_issuer(s):
    assert s.gate.held(s.clock.t)[0] is None
    granted(s)
    lease, received, _, why = s.gate.held(s.clock.t)
    assert (lease.sequence, received, why) == (2, s.clock.t, "")
    s.clock.t += 0.30
    assert s.gate.held(s.clock.t)[0] is None
