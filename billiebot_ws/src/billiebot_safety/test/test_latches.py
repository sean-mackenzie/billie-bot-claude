"""E1: the local latch record (SW §23.7; SVO-SAF-007 part, SVO-SAF-010 part)."""

import json

import pytest

from billiebot_safety.latches import FILE, Latch, LatchStore, State, StoreError

STATE = State({"FLT-OP-STOP": Latch("FLT-OP-STOP", 123, "r", "d")}, 9, {"instance": "i", "FLT-BASE-TRACK": 1}, True)


def test_round_trip(tmp_path):
    s = LatchStore(tmp_path / "new" / "dir")
    s.save(STATE)
    assert s.load() == (STATE, "") and [p.name for p in s.directory.iterdir()] == [FILE]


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
