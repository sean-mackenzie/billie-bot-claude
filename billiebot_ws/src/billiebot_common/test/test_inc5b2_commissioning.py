"""INC-5B2 regressions of the commissioning boundary (INC5-F02, -F07; #91; V2-SAF-022, -023).

Each test named `h1_*` failed on the unmodified code of 6dab631. Records, entries and AARs are SYNTHETIC and run-local; they authorize nothing on any
robot. Storage and clocks are the test's."""

import threading
from types import SimpleNamespace

import pytest
from billiebot_common import commissioning as cm
from conftest import BASIC, command, motor_entry
from test_commissioning import _software, refused, world  # noqa: F401
from test_inc5b_commissioning import Blocked, within

GAINS, PWM = command("u", arguments=["20:12:0:50"]), command("o", "NONZERO", 60.0, 1.0)
BURST = 0.5


def session(world, commands=(), **kw):
    """CB-6 with b, e, r and non-zero m for 0.5 s; `m 1 1` released at t = 0 and on record."""
    w = world(motor_entry("CB-6", [*BASIC, command("m", "NONZERO", 6.0, BURST), *commands]), **kw)
    s = w.admit()
    wire = []
    s.open("motor_nano", lambda: None)
    assert s.dispatch("m 1 1", lambda x: wire.append(x) or True) and s.settle()
    return w, s, wire


def tool(s, wire, line, out):
    """One thread, as the E2 adapter: dispatch, then the stop if it is due."""
    def write(x):
        wire.append(x)
        return True
    try:
        s.dispatch(line, write)
        out.append("SENT")
    except cm.Refused as exc:
        out.append("; ".join(exc.reasons))
    if s.stop_due():
        s.dispatch(cm.STOP, write)
        out.append(cm.STOP)


@pytest.mark.parametrize("line", ["e", "b", "r", "m 2 2"])
def test_h1_a_pending_line_gives_way_to_the_stop_of_a_burst(world, monkeypatch, line):
    """0.500 s of burst. The intent of `line` waits for the storage; at 0.510 s the tool's one thread must be back and send the zero, with the storage still
    blocked. `m 2 2` is the control: H1 let it give way. Released at 1.500 s, H1 wrote the diagnostic before the zero."""
    w, s, wire = session(world)
    storage, out = Blocked(monkeypatch), []
    t = threading.Thread(target=tool, args=(s, wire, line, out), daemon=True)
    t.start()
    assert storage.entered.wait(5.0)
    w.clock.step(0.510)
    try:
        t.join(2.0)
        blocked, seen = t.is_alive(), list(wire)
    finally:
        w.clock.step(0.990)
        storage.free.set()
    t.join(5.0)
    assert not blocked, f"stop due and the tool still waits; after the storage returned at 1.500 s the wire has {wire}"
    assert seen == wire == ["m 1 1", cm.STOP] and "burst" in out[0], (wire, out)
    assert [(j["line"], j["decision"]) for j in w.journal() if j["event"] == "COMMAND"] == [("m 1 1", "ALLOWED"), (line, "REFUSED"), (cm.STOP, "ALLOWED")]
    assert s.unlogged == 0


@pytest.mark.parametrize("line", ["e", "u 20:12:0:50", "o 0 0", "o 5 5", "m 2 0"])
@pytest.mark.parametrize("at, ok", [(0.499, True), (0.5, False), (0.501, False)])
def test_h1_at_the_end_of_the_burst_only_the_stop_is_permitted(world, line, at, ok):
    """Asked for directly, with storage in order. Permitted gains and the other form of zero are no exception; the limit is the one of `stop_due`, equality included."""
    w, s, wire = session(world, [GAINS, PWM])
    w.clock.step(at)
    assert s.stop_due() is not ok
    if ok:
        assert s.dispatch(line, lambda x: wire.append(x) or True)
        return
    refused(lambda: s.dispatch(line, lambda x: wire.append(x) or True), "burst")
    assert wire == ["m 1 1"] and s.dispatch(cm.STOP, lambda x: wire.append(x) or True) and not s.stop_due()
    assert s.dispatch("e", lambda x: wire.append(x) or True), "after the stop a diagnostic is its own permission again"


@pytest.mark.parametrize("line", ["u 20:12:0:50", "o 0 0"])
def test_h1_gains_and_the_other_zero_give_way_while_they_wait(world, monkeypatch, line):
    w, s, wire = session(world, [GAINS, PWM])
    storage, out = Blocked(monkeypatch), []
    t = threading.Thread(target=tool, args=(s, wire, line, out), daemon=True)
    t.start()
    assert storage.entered.wait(5.0)
    w.clock.step(BURST)
    try:
        t.join(2.0)
        blocked, seen = t.is_alive(), list(wire)
    finally:
        storage.free.set()
    t.join(5.0)
    assert not blocked and seen == wire == ["m 1 1", cm.STOP], wire


def test_with_several_callers_every_pending_line_gives_way(world, monkeypatch):
    w, s, wire = session(world, [GAINS])
    storage, outs = Blocked(monkeypatch), {x: [] for x in ("e", "b", "r", "u 20:12:0:50", "m 2 2")}
    threads = [threading.Thread(target=tool, args=(s, wire, x, out), daemon=True) for x, out in outs.items()]
    for t in threads:
        t.start()
    assert storage.entered.wait(5.0)
    w.clock.step(0.510)
    try:
        for t in threads:
            t.join(2.0)
        assert not any(t.is_alive() for t in threads)
        assert wire[0] == "m 1 1" and set(wire[1:]) == {cm.STOP}, wire
    finally:
        storage.free.set()
    assert s.settle() and s.unlogged == 0 and all(o[0] != "SENT" for o in outs.values())
    assert {j["line"] for j in w.journal() if j.get("decision") == "ALLOWED" and j["event"] == "COMMAND"} == {"m 1 1", cm.STOP}


@pytest.mark.parametrize("line", ["e", "b", "r"])
@pytest.mark.parametrize("end", ["abort", "expiry", "duration"])
def test_a_pending_diagnostic_gives_way_to_every_end_of_the_session(world, monkeypatch, line, end):
    w = world(motor_entry("CB-6", [*BASIC, command("m", "NONZERO", 6.0, 30.0)]))
    if end == "expiry":
        w.aar["validity"]["not_after"] = "2027-01-10T12:00:01.500Z"
    elif end == "duration":
        w.aar["validity"]["max_duration"]["value"] = 1.5
    s, wire, out = w.admit(), [], []
    s.open("motor_nano", lambda: None)
    s.dispatch("m 1 1", lambda x: wire.append(x) or True)
    s.settle()
    storage = Blocked(monkeypatch)
    t = threading.Thread(target=tool, args=(s, wire, line, out), daemon=True)
    t.start()
    assert storage.entered.wait(5.0)
    s.finish(cm.ABORTED, "the operator") if end == "abort" else w.clock.step(1.5)
    try:
        t.join(2.0)
        assert not t.is_alive() and wire == ["m 1 1", cm.STOP]
    finally:
        storage.free.set()
    assert s.settle() and wire == ["m 1 1", cm.STOP]


@pytest.mark.parametrize("what", ["the AAR changed", "the journal fails"])
def test_a_diagnostic_is_not_released_on_what_the_storage_shows(world, monkeypatch, what):
    """The storage answers before the burst ends, and what it says ends the session: the diagnostic is refused, the zero is due and passes."""
    w, s, wire = session(world)
    out = []
    if what == "the AAR changed":
        w.aar_path.write_text(w.aar_path.read_text() + "\n")
    else:
        def broken(fd):
            raise OSError("disk")
        monkeypatch.setattr(cm.os, "fsync", broken)
    tool(s, wire, "e", out)
    assert wire == ["m 1 1", cm.STOP] and ("changed" if what == "the AAR changed" else "journal") in out[0], (wire, out)
    monkeypatch.undo()
    if what == "the journal fails":
        assert [r["event"] for r in s.lost] == ["INTENT"], "the record that was lost is counted"


# ------------------------------------------------------------------ an unfinished line (V2-MOB-009, INC3-F01)
def executed(wire):
    """What the firmware of the Motor Nano executes of these bytes: the simulator's port of RevB."""
    fw = SimpleNamespace(lines=[], buf="")
    for c in "".join(wire):
        if c != "\r":
            fw.buf += c
            continue
        cmd, args, k = "", ["", ""], 0
        for x in fw.buf:                                     # ROSArduinoBridge.ino L300-335: a letter without an argument replaces the command
            if x == " ":
                k = min(k + 1, 2)
            elif k == 0:
                cmd = x
            else:
                args[k - 1] += x
        fw.lines.append((cmd, *(int("".join(_digits(a)) or 0) for a in args)))
        fw.buf = ""
    return fw.lines


def _digits(a):
    """atoi: the leading digits."""
    for c in a:
        if not c.isdigit():
            return
        yield c


@pytest.mark.parametrize("error", [False, True], ids=["cut off", "port error"])
@pytest.mark.parametrize("line, taken, after", [("m 5 5", "m 5", ("m", 5, 0)), ("m 0 5", "m 0 5", ("m", 0, 5)), ("o 5 5", "o 5", ("o", 5, 0)),
                                                ("u 20:12:0:50", "u 2", ("u", 2, 0))])
def test_h1_nothing_follows_an_unfinished_line_that_may_move(world, line, taken, after, error):
    """The device took only the beginning. A stop after it would complete it: the wheel would turn, on the word of the stop, or the stop would be swallowed. H1
    gave the stop. Now the session is silent, and the auto-stop of the firmware is what ends the output."""
    assert executed([taken, "m 0 0\r"])[0] == after, "why no line may follow"
    w, s, wire = session(world, [GAINS, PWM])
    port = ["m 1 1\r"]

    def cut(x):
        port.append(taken)
        if error:
            raise OSError("port lost")
        return False
    if error:
        with pytest.raises(OSError):
            s.dispatch(line, cut)
    else:
        assert not s.dispatch(line, cut)
    assert s.state == cm.ABORTED and not s.stop_due(), "no line is asked for that would complete the fragment"
    for x in (cm.STOP, "e", "m 0 0", "m 1 1"):
        refused(lambda x=x: s.dispatch(x, lambda y: port.append(y + "\r") or True), "would complete it")
        refused(lambda x=x: s.authorize(x), "would complete it")
    s.finish()
    assert executed(port) == [("m", 1, 1)] and s.silent and s.settle()
    assert [(j["line"], j["written"]) for j in w.journal() if j["event"] == "COMMAND" and j["decision"] == "ALLOWED"] == [("m 1 1", True), (line, False)]


@pytest.mark.parametrize("line, taken", [("e", ""), ("b", "b"), ("m 0 0", "m 0"), ("o 0 0", "o 0")])
def test_the_beginning_of_a_harmless_line_does_not_forbid_the_stop(world, line, taken):
    assert executed([taken, "m 0 0\r"])[0][1:] == (0, 0)
    w, s, wire = session(world, [PWM])
    assert not s.dispatch(line, lambda x: False)
    assert s.state == cm.ABORTED and s.stop_due() and s.dispatch(cm.STOP, lambda x: True) and not s.stop_due()
