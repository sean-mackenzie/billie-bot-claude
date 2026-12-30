"""E1: the local latch record (SW §23.7; SVO-SAF-007 part, SVO-SAF-010 part)."""

import json

import pytest

from billiebot_safety.latches import FILE, WITNESS, Latch, LatchStore, State, StoreError

STATE = State({"FLT-OP-STOP": Latch("FLT-OP-STOP", 123, "r", "d")}, 9, {"instance": "i", "FLT-BASE-TRACK": 1}, True)


def test_round_trip(tmp_path):
    s = LatchStore(tmp_path / "new" / "dir")
    s.save(STATE)
    assert s.load() == (STATE, "") and sorted(p.name for p in s.directory.iterdir()) == sorted((FILE, WITNESS))


def test_a_missing_record_is_a_problem(tmp_path):
    state, problem = LatchStore(tmp_path).load()
    assert state == State({}) and "no latch record" in problem


@pytest.mark.parametrize("change", [lambda d: d.update(epoch=1), lambda d: d["latches"].clear(), lambda d: d.pop("sha256"), lambda d: d.pop("authority"),
                                    lambda d: d.update(format="x"), lambda d: d.update(latches=[{"code": 1}])])
def test_changed_content_is_not_trusted_and_is_kept(tmp_path, change):
    s = LatchStore(tmp_path)
    s.save(STATE)
    doc = json.loads(s.path.read_text())
    change(doc)
    s.path.write_text(json.dumps(doc))
    state, problem = s.load()
    assert state.latches == {} and "not trusted" in problem
    assert not s.path.exists() and len(list(tmp_path.glob(f"{FILE}.unreadable-*"))) == 1


def test_a_failed_write_keeps_the_old_record(tmp_path, monkeypatch):
    import billiebot_safety.latches as module
    s = LatchStore(tmp_path)
    s.save(STATE)

    def fail(*a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(module.os, "replace", fail)
    with pytest.raises(StoreError, match="No space"):
        s.save(State({}, 10))
    monkeypatch.undo()
    assert s.load() == (STATE, "")


def test_no_directory():
    with pytest.raises(StoreError):
        LatchStore("")


# --------------------------------------------------------------------- recency (V2-SAF-007, -010; #90)
def old_copy(s, state=STATE):
    """A valid record, put aside; then a later one is written."""
    s.save(state)
    before = {p.name: p.read_bytes() for p in s.directory.iterdir()}
    s.save(State({**state.latches, "FLT-CFG": Latch("FLT-CFG", 5, "r", "d")}, 10))
    return before


def test_an_older_valid_record_put_back_is_recognized(tmp_path):
    s = LatchStore(tmp_path)
    before = old_copy(s)
    s.path.write_bytes(before[FILE])
    state, problem = LatchStore(tmp_path).load()
    assert "rolled back" in problem and state == STATE, "what it says did happen; that something is missing is the problem"
    assert list(tmp_path.glob(f"{FILE}.rolled-back-*"))
    n = LatchStore(tmp_path)
    n.load()
    n.save(state)
    assert LatchStore(tmp_path).load() == (STATE, ""), "the next record is newer than both"


def test_record_and_witness_put_back_together_are_not_recognized(tmp_path):
    """The stated limit of this record: its trust boundary is the state directory."""
    s = LatchStore(tmp_path)
    before = old_copy(s)
    for name, data in before.items():
        (tmp_path / name).write_bytes(data)
    assert LatchStore(tmp_path).load() == (STATE, "")


@pytest.mark.parametrize("damage", [lambda p: p.unlink(), lambda p: p.write_text("{}"), lambda p: p.write_text(p.read_text().replace(": 1,", ": 0,")),
                                    lambda p: p.write_bytes(b"\xff\xfe")])
def test_a_lost_or_changed_witness_leaves_the_recency_open(tmp_path, damage):
    s = LatchStore(tmp_path)
    s.save(STATE)
    damage(s.witness)
    state, problem = LatchStore(tmp_path).load()
    assert state == STATE and "unknown recency" in problem


class Killed(BaseException):
    pass


@pytest.mark.parametrize("call, survives", [(1, False), (2, True)])
def test_a_crash_between_the_steps_leaves_a_whole_record(tmp_path, monkeypatch, call, survives):
    """Killed at the rename of the record (1) or of the witness (2): never a false alarm. The new record counts in what it adds; its clear and its end of
    authority were not confirmed and do not count (INC-5B; before, a record newer than its witness counted as a whole)."""
    import billiebot_safety.latches as module
    s = LatchStore(tmp_path)
    s.save(STATE)
    real, calls = module.os.replace, []

    def replace(a, b):
        calls.append(b)
        if len(calls) == call:
            raise Killed
        real(a, b)
    monkeypatch.setattr(module.os, "replace", replace)
    new = State({}, 11)
    with pytest.raises(Killed):
        s.save(new)
    monkeypatch.undo()
    assert LatchStore(tmp_path).load() == (State(STATE.latches, 11, None, True) if survives else STATE, "")


def test_a_failure_after_the_rename_is_a_failure_and_no_revision_is_used_twice(tmp_path, monkeypatch):
    import billiebot_safety.latches as module
    s = LatchStore(tmp_path)
    s.save(STATE)
    real, fail = module.os.fsync, []

    def fsync(fd):
        import stat
        if fail and stat.S_ISDIR(module.os.fstat(fd).st_mode):
            raise OSError(5, "Input/output error")
        real(fd)
    monkeypatch.setattr(module.os, "fsync", fsync)
    fail.append(1)
    for epoch in (20, 21):
        with pytest.raises(StoreError, match="Input/output"):
            s.save(State({}, epoch))
    fail.clear()
    s.save(State({}, 22))
    doc = json.loads(s.path.read_text())
    assert (doc["revision"], doc["epoch"]) == (4, 22) and LatchStore(tmp_path).load() == (State({}, 22), "")


def test_an_unreadable_record(tmp_path):
    s = LatchStore(tmp_path)
    s.save(STATE)
    s.path.unlink()
    s.path.mkdir()                                       # also for root, who may read every file
    state, problem = LatchStore(tmp_path).load()
    assert state == State({}) and "unreadable" in problem


# ------------------------------------------------------------------- a supervisor without a valid configuration
def test_an_invalid_start_keeps_what_was_latched_and_records_its_own_fault_and_stops(tmp_path):
    from billiebot_safety.latches import Inhibited
    LatchStore(tmp_path).save(STATE)
    r = Inhibited(tmp_path, "FLT-CFG", "text", "no snapshot", 7)
    assert set(r.state.latches) == {"FLT-OP-STOP", "FLT-CFG"} and r.unsaved
    r.save()
    r.latch("FLT-NAV-FOREIGN", "text", "x", 8)
    r.save()
    state, problem = LatchStore(tmp_path).load()
    assert problem == "" and set(state.latches) == {"FLT-OP-STOP", "FLT-CFG", "FLT-NAV-FOREIGN"} and state.authority and state.epoch == 9
    assert "earlier latches are not known" not in state.latches["FLT-CFG"].detail


def test_an_invalid_start_says_when_it_cannot_record(tmp_path, monkeypatch):
    from billiebot_safety.latches import Inhibited
    r = Inhibited("", "FLT-CFG", "text", "no snapshot", 7)
    r.save()
    assert "no state directory" in r.problem and r.unsaved and "FLT-CFG" in r.state.latches
    (tmp_path / "file").write_text("")
    r = Inhibited(tmp_path / "file", "FLT-CFG", "text", "no snapshot", 7)
    r.save()
    assert "not written" in r.problem and r.unsaved and "not known" in r.state.latches["FLT-CFG"].detail


def test_a_failed_write_is_not_repeated_at_once():
    """INC-5: writes to a slow, failing disk one after the other left the supervisor no time to answer the operator."""
    from billiebot_safety.spaced import RETRY, Spaced
    now, tried = [0.0], []

    def save(ok, takes=0.4):
        tried.append(now[0])
        now[0] += takes
        return ok
    spaced = Spaced(lambda: now[0])
    assert not spaced(lambda: save(False))
    for _ in range(100):                                     # 0.05 s cycles
        now[0] += 0.05
        spaced(lambda: save(False))
    assert all(b - a >= 0.4 + RETRY for a, b in zip(tried, tried[1:])) and len(tried) >= 4
    now[0] += RETRY
    n = len(tried)
    assert spaced(lambda: save(True)) and spaced(lambda: save(True)) and len(tried) == n + 2, "after a success nothing waits"
