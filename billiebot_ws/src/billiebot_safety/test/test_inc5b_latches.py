"""INC-5B regressions of the latch record (INC5-F03; #90; V2-SAF-007, -010; SW §23.7): a clear that was refused or never finished does not take effect at the
next start. `h0_*` failed on the unmodified code of 0c25dfe through the interface it had. Every record lies in a test directory."""

import errno
import json
import os

import pytest

import billiebot_safety.latches as module
from billiebot_safety import supervisor_core as core
from billiebot_safety.latches import FILE, WITNESS, Inhibited, Latch, LatchStore, State, StoreError
from world import GW, MAN, World

STOP, TRACK = Latch("FLT-OP-STOP", 123, "r", "d"), Latch("FLT-BASE-TRACK", 124, "r2", "d2")
BOTH = State({x.code: x for x in (STOP, TRACK)}, 9)


def codes(directory):
    return set(LatchStore(directory).load()[0].latches)


def witness_fails(monkeypatch):
    real = module._replace

    def replace(path, doc):
        if path.name == WITNESS:
            raise OSError(errno.EIO, "Input/output error")
        real(path, doc)
    monkeypatch.setattr(module, "_replace", replace)


def restarted(w):
    return World(w.dir, w.cfg, w.t, fresh_store=False)


# ------------------------------------------------------------------ the finding
def test_h0_a_clear_that_was_refused_does_not_take_effect_at_the_next_start(tmp_path, monkeypatch):
    """The operator clears FLT-OP-STOP; the record is replaced, the witness is not. The clear is refused; a restart must find the latch."""
    w = World(tmp_path).ready()
    w.s.request_stop("any_node", "test", "", w.t)
    assert w.s.save() and codes(tmp_path) == {core.FLT_STOP}
    witness_fails(monkeypatch)
    cleared, refused, _ = w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)
    assert not cleared and refused and core.FLT_STOP in w.s.state.latches
    monkeypatch.undo()
    s = restarted(w).s                                       # the process ends before the next attempt
    assert core.FLT_STOP in s.state.latches and s.mode == core.FAULT_LATCHED
    assert core.FLT_STOP in restarted(w).s.state.latches, "nor at the one after it"


def test_the_restored_latch_needs_the_operator_and_can_then_be_cleared(tmp_path, monkeypatch):
    w = World(tmp_path).ready()
    w.s.request_stop("any_node", "test", "", w.t)
    w.s.save()
    witness_fails(monkeypatch)
    w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)
    monkeypatch.undo()
    n = restarted(w)
    n.identity()
    n.identity(host=n.s.compat.peer)
    n.run(1.2)
    ok, n.sid, why = n.s.open_session(GW, "click", n.t)
    assert ok, why
    n.run(1.2)
    assert not n.request(MAN)[0] and n.s.mode == core.FAULT_LATCHED
    assert n.s.clear(GW, n.sid, [core.FLT_STOP], n.t)[0] == [core.FLT_STOP]
    assert not n.s.authorized and core.FLT_STOP not in restarted(n).s.state.latches


# ------------------------------------------------------------------ every step of one transaction
class Killed(BaseException):
    pass


class Steps:
    """The system calls of a save in their order; the n-th fails, or the process ends in front of it."""
    NAMES = ("write record", "flush record", "rename record", "flush directory", "write witness", "flush witness", "rename witness", "flush directory again")

    def __init__(self, monkeypatch, n, exc):
        self.n, self.exc, self.seen = n, exc, 0
        real_open, real_fsync, real_replace = open, os.fsync, os.replace

        def step(call):
            def f(*a, **k):
                self.seen += 1
                if self.seen == self.n:
                    raise self.exc
                return call(*a, **k)
            return f
        monkeypatch.setattr(module, "open", step(real_open), raising=False)
        monkeypatch.setattr(module.os, "fsync", step(real_fsync))
        monkeypatch.setattr(module.os, "replace", step(real_replace))


CLEARS = {"one of two": ({"FLT-OP-STOP"}, State({TRACK.code: TRACK}, 9)), "both": ({"FLT-OP-STOP", "FLT-BASE-TRACK"}, State({}, 9))}


@pytest.mark.parametrize("clear", sorted(CLEARS))
@pytest.mark.parametrize("n", range(1, 9), ids=Steps.NAMES)
@pytest.mark.parametrize("how", ["error", "killed"])
def test_h0_an_unfinished_clear_leaves_the_latch(tmp_path, monkeypatch, how, n, clear):
    """After the last step but one the whole record is confirmed. The last, the second flush of the directory, only decides what a loss of power leaves,
    and that is the state before: safe, and no reason to call the clear a failure."""
    gone, after = CLEARS[clear]
    s = LatchStore(tmp_path)
    s.save(BOTH)
    steps = Steps(monkeypatch, n, OSError(errno.EIO, "Input/output error") if how == "error" else Killed())
    done = False
    try:
        s.save(after)
        done = True
    except (StoreError, Killed):
        pass
    assert steps.seen >= n
    monkeypatch.undo()
    confirmed = n == 8
    assert done is (confirmed and how == "error")
    for _ in range(3):                                       # and at every later start, until somebody clears it
        assert codes(tmp_path) == (set(after.latches) if confirmed else set(BOTH.latches))
    if not done and not confirmed:                           # the supervisor has restored it and tries again, then clears again
        s.save(BOTH)
        assert codes(tmp_path) == set(BOTH.latches)
        s.save(after)
        assert codes(tmp_path) == set(after.latches) and gone


@pytest.mark.parametrize("n", range(1, 9), ids=Steps.NAMES)
@pytest.mark.parametrize("how", ["error", "killed"])
def test_an_interrupted_set_never_loses_what_was_latched_before(tmp_path, monkeypatch, how, n):
    s = LatchStore(tmp_path)
    s.save(State({STOP.code: STOP}, 9))
    Steps(monkeypatch, n, OSError(errno.EIO, "x") if how == "error" else Killed())
    try:
        s.save(BOTH)
    except (StoreError, Killed):
        pass
    monkeypatch.undo()
    state, problem = LatchStore(tmp_path).load()
    assert STOP.code in state.latches and problem == ""
    assert (TRACK.code in state.latches) == (n > 3), "on the disk from the rename on"


@pytest.mark.parametrize("before, after", [(True, False), (False, True)])
@pytest.mark.parametrize("n", range(1, 9), ids=Steps.NAMES)
def test_h0_an_unfinished_change_of_authority_counts_as_authority(tmp_path, monkeypatch, n, before, after):
    """The end of authority counts when it is confirmed; its beginning from the moment it may be on the disk."""
    s = LatchStore(tmp_path)
    s.save(State({}, 9, authority=before))
    Steps(monkeypatch, n, Killed())
    with pytest.raises(Killed):
        s.save(State({}, 10, authority=after))
    monkeypatch.undo()
    got = LatchStore(tmp_path).load()[0].authority
    assert got is ((n < 8) if before else (n > 3))


def test_a_loss_of_power_after_a_clear_can_only_bring_the_latch_back(tmp_path):
    """The rename of the witness was not flushed: the older witness is there again."""
    s = LatchStore(tmp_path)
    s.save(BOTH)
    old = s.witness.read_bytes()
    s.save(State({}, 9))
    assert codes(tmp_path) == set()
    s.witness.write_bytes(old)
    assert codes(tmp_path) == set(BOTH.latches)


@pytest.mark.parametrize("damage", ["missing", "corrupt"])
def test_without_a_witness_an_unconfirmed_clear_is_undone_as_well(tmp_path, damage):
    s = LatchStore(tmp_path)
    s.save(BOTH)
    s.save(State({}, 9))
    s.witness.unlink() if damage == "missing" else s.witness.write_text("{}")
    state, problem = LatchStore(tmp_path).load()
    assert set(state.latches) == set(BOTH.latches) and "unknown recency" in problem


def test_later_failures_keep_the_first_confirmed_state(tmp_path, monkeypatch):
    """Three attempts in a row fail at the witness; the latch of the last confirmed record is not forgotten on the way."""
    s = LatchStore(tmp_path)
    s.save(BOTH)
    witness_fails(monkeypatch)
    for after in (State({TRACK.code: TRACK}, 9), State({}, 9), State({}, 10)):
        with pytest.raises(StoreError):
            s.save(after)
        assert codes(tmp_path) == set(BOTH.latches)
    n = LatchStore(tmp_path)                                 # another process, on the same failing storage
    state, _ = n.load()
    with pytest.raises(StoreError):
        n.save(State({}, 11))
    monkeypatch.undo()
    assert codes(tmp_path) == set(BOTH.latches) == set(state.latches)


def test_an_unrelated_latch_and_a_new_one_survive_a_refused_clear(tmp_path, monkeypatch):
    w = World(tmp_path).ready()
    w.s.request_stop("any_node", "test", "", w.t)
    w.s.latch(w.t, core.FLT_CFG, "conflict")
    w.s.save()
    witness_fails(monkeypatch)
    w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)
    w.s.latch(w.t, core.FLT_FOREIGN, "goal")
    w.s.save()
    monkeypatch.undo()
    assert {core.FLT_STOP, core.FLT_CFG, core.FLT_FOREIGN} <= set(restarted(w).s.state.latches)


def test_a_start_without_a_configuration_keeps_a_latch_whose_clear_was_not_finished(tmp_path, monkeypatch):
    s = LatchStore(tmp_path)
    s.save(BOTH)
    witness_fails(monkeypatch)
    with pytest.raises(StoreError):
        s.save(State({}, 9))
    monkeypatch.undo()
    r = Inhibited(tmp_path, "FLT-CFG", "text", "no snapshot", 7)
    assert r.save() and codes(tmp_path) == {*BOTH.latches, "FLT-CFG"}


def test_the_record_says_what_is_not_confirmed(tmp_path):
    s = LatchStore(tmp_path)
    s.save(BOTH)
    s.save(State({TRACK.code: TRACK}, 9))
    doc = json.loads((tmp_path / FILE).read_text())
    assert [x["code"] for x in doc["removed"]] == ["FLT-OP-STOP"] and doc["authority_before"] is False
    assert LatchStore(tmp_path).load() == (State({TRACK.code: TRACK}, 9), "")


def test_the_status_names_a_witness_that_was_not_flushed(tmp_path, monkeypatch):
    w = World(tmp_path).ready()
    w.s.request_stop("any_node", "test", "", w.t)
    w.s.save()
    Steps(monkeypatch, 8, OSError(errno.EIO, "x"))
    assert w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)[0] == [core.FLT_STOP] and not w.s.store_problem
    assert "loss of power" in w.s.store_note
    monkeypatch.undo()
    w.s.unsaved = True
    assert w.s.save() and w.s.store_note == ""
