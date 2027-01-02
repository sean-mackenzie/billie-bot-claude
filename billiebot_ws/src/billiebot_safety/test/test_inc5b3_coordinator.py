"""INC-5B3 regressions of INC5-F04-C (#44; V2-PWR-011; IG-024): a coordinator that is started again goes on where the former one ended.

`h2_*` failed on the unmodified code of 7bafce4. The coordinator core is driven as its node drives it, with the real record on a disk and a controlled clock. The owners are
simulated: what they were asked (calls), what they did (effects) and what the coordinator learned (acknowledgements) are three lists. They keep the contract of
ShutdownStep.srv: a step of a shutdown that is done is answered and not done again. Nothing here says that a real host is stopped once."""

import json
import threading

import pytest

from billiebot_safety import shutdown_core as sc

try:
    from billiebot_safety import shutdown_record as rec
except ImportError:                                          # 7bafce4
    rec = None

STEPS = [sc.FLUSH, sc.MARKER, sc.NOTIFY, sc.STOP_PI, sc.STOP_JETSON]
ORDER = [1, 2, 3, 4, 5]
N1, N2 = 7001, 5002                                          # the later one is the smaller one
DONE = sc.Stop(True, True)


class Crash(Exception):
    pass


class Owners:
    """One per step. `refuse`, `silent`: by step. An effect is made once for a shutdown and a step; the answer is given again."""

    def __init__(self, refuse=(), silent=()):
        self.calls, self.effects, self.acks, self.refuse, self.silent = [], [], [], set(refuse), set(silent)

    def ask(self, request, phase):
        """None: no answer."""
        step = sc.STEPS[phase]
        self.calls.append((request, step))
        if step in self.refuse:
            return False
        if (request, step) not in self.effects:
            self.effects.append((request, step))
        return None if step in self.silent else True

    def of(self, what, request=N1):
        return [s for r, s in getattr(self, what) if r == request]


class Rig:
    """One coordinator at a time. crash: (step, moment) at which the process ends, once."""

    MOMENTS = ("before the dispatch", "after the dispatch", "after the effect", "after the answer", "after the record")

    def __init__(self, directory, owners=None, crash=None, start="boot-1", disk="good"):
        self.times = 1                                       # crashes of that kind
        self.dir, self.o, self.at, self.start_id, self.disk, self.t, self.k = directory, owners or Owners(), crash, start, disk, 100.0, None
        self.start()

    def start(self):
        self.k = sc.Shutdown(3.0)
        if rec is None:
            return self
        self.k.host_start, self.k.recorded = self.start_id, 0
        self.p = rec.Progress.__new__(rec.Progress)          # without its thread
        self.p.path = self.dir / rec.FILE
        former, self.problem = self.p._load()
        if former is not None:
            self.k.restore(former, self.t)
        return self

    def save(self):
        if rec is None or not self.k.revision or self.k.recorded == self.k.revision:
            return
        if self.disk == "good":
            self.k.record_problem = self.p.write(self.k.body())
            self.k.recorded = self.k.revision if not self.k.record_problem else self.k.recorded
        elif self.disk == "failing":
            self.k.record_problem = "record of progress not written: the test"

    def dies(self, phase, moment):
        if self.at == (sc.STEPS.get(phase), moment):
            self.times -= 1
            self.at = self.at if self.times else None
            raise Crash

    def cycle(self, request=N1, supervisor="sup-1", stop=DONE):
        k = self.k
        if request:
            k.on_status(supervisor, request, "battery", stop, self.t)
        self.save()
        p = k.step(self.t)
        self.save()
        if p is not None:
            self.dies(p, "before the dispatch")
            if self.at == (sc.STEPS[p], "after the dispatch"):
                self.o.calls.append((k.key[1], sc.STEPS[p]))          # it arrived, and the coordinator ends before the owner has done anything
                self.dies(p, "after the dispatch")
            answer = self.o.ask(k.key[1], p)
            self.dies(p, "after the effect")
            if answer is not None:
                k.answer(p, k.key, answer, [] if answer else ["refused by the test"], self.t)
                self.dies(p, "after the answer")
                if answer:
                    self.o.acks.append((k.key[1], sc.STEPS[p]))
                self.save()
                self.dies(p, "after the record")
        self.t = round(self.t + 0.05, 6)

    def run(self, seconds=70.0, until=sc.ENDED, **kw):
        """A crash is followed by the next start 1 s later."""
        end = self.t + seconds
        while self.t < end and self.k.phase != until:
            try:
                self.cycle(**kw)
            except Crash:
                self.t += 1.0
                self.start()
        return self


def test_h2_a_sequence_that_has_ended_stays_ended(tmp_path):
    """Request 1, all owners done, ENDED; the same request again; then the same request to a coordinator that was started again. 7bafce4 asked 1 to 5, nobody, 1 to 5."""
    r = Rig(tmp_path).run()
    assert r.k.phase == sc.ENDED and r.o.of("calls") == ORDER and r.k.clean
    for _ in range(100):
        r.cycle()
    assert r.o.of("calls") == ORDER
    for _ in range(3):
        r.start()
        for _ in range(100):
            r.cycle()
        assert (r.o.of("calls"), r.o.of("effects"), r.k.phase, r.k.clean, r.k.notified, r.k.failures) == (ORDER, ORDER, sc.ENDED, True, True, [])
    assert sc.NOTICE == "The battery bus remains energized" and sc.NOTICE in r.k.notice and "not confirmed" not in r.k.notice


@pytest.mark.parametrize("moment", Rig.MOMENTS)
@pytest.mark.parametrize("step", ORDER)
def test_h2_every_step_has_one_effect_whenever_the_coordinator_dies(tmp_path, step, moment):
    r = Rig(tmp_path, crash=(step, moment)).run()
    assert r.at is None, "the stimulus did not occur"
    assert r.k.phase == sc.ENDED and r.o.of("effects") == ORDER, "each once and in order"
    known = moment == "after the record"
    again = moment in ("after the dispatch", "after the effect", "after the answer")
    assert r.o.of("calls") == sorted(ORDER + ([step] if again else [])), "only what has no result is asked again" if not known else "nothing is asked again"
    assert r.o.of("acks") == ORDER and (r.k.flushed, r.k.clean, r.k.notified, r.k.failures) == (True, True, True, [])
    left = json.loads((tmp_path / rec.FILE).read_text())
    assert left["ended"] and {k: x["state"] for k, x in left["steps"].items()} == dict.fromkeys("12345", "done")
    assert left["steps"][str(step)]["attempts"] == (1 if known else 2), "a marker in front of the dispatch is no completion"


def test_a_crash_after_every_single_step_and_one_during_the_wait_for_the_end_of_motion(tmp_path):
    r = Rig(tmp_path)
    r.cycle(stop=sc.Stop(True, False))
    assert r.k.phase == sc.WAIT and r.o.calls == []
    r.start()
    assert r.k.phase == sc.WAIT
    r.cycle(stop=sc.Stop(True, False))
    assert r.o.calls == [], "the end of motion is waited for again, within its bound"
    for step in ORDER:
        r.at = (step, "after the record")
        r.run(5.0)
    r.run()
    assert r.o.of("calls") == r.o.of("effects") == ORDER and r.k.clean


@pytest.mark.parametrize("moment", ["after the dispatch", "after the effect"])
def test_a_coordinator_that_dies_again_and_again_asks_a_bounded_number_of_times(tmp_path, moment):
    r = Rig(tmp_path, crash=(sc.STEPS[sc.STOP_PI], moment))
    r.times = 99
    r.run()
    assert r.o.of("calls").count(4) == sc.ATTEMPTS and r.o.of("effects").count(4) == (moment == "after the effect")
    assert r.k.phase == sc.ENDED and any("no answer was recorded" in f for f in r.k.failures) and r.o.of("effects")[-1] == 5


@pytest.mark.parametrize("step", ORDER)
@pytest.mark.parametrize("how", ["refuse", "silent"])
def test_a_step_that_failed_is_over_after_a_restart_and_nothing_is_clean(tmp_path, step, how):
    """silent: the effect was made and the answer lost. Reported as failed, not made again, and no marker without a confirmed flush."""
    r = Rig(tmp_path, Owners(**{how: [step]})).run()
    asked = [s for s in ORDER if not (step == 1 and s == 2)]
    assert r.o.of("calls") == asked and r.k.clean is (step not in (1, 2)) and r.k.flushed is (step != 1)
    failures = list(r.k.failures)
    assert failures and r.o.of("effects").count(step) == (how == "silent")
    r.start()
    for _ in range(100):
        r.cycle()
    assert r.o.of("calls") == asked and r.k.failures == failures and r.k.clean is (step not in (1, 2)), "neither skipped work nor a false marker comes of a restart"


def test_a_crash_between_the_failed_flush_and_the_rest_asks_for_no_marker(tmp_path):
    r = Rig(tmp_path, Owners(refuse=[1]), crash=(1, "after the record")).run()
    assert r.o.of("calls") == [1, 3, 4, 5] and not r.k.clean and any("flush was not confirmed" in f for f in r.k.failures)


# ------------------------------------------------------------------------------------ which shutdown it is
def test_h2_another_number_is_another_shutdown_also_a_smaller_one(tmp_path):
    """The record of the supervisor was lost and it counts, or draws, anew. 7bafce4 left out any request whose number was not higher."""
    r = Rig(tmp_path).run()
    r.start()
    r.k.on_status("sup-2", N2, "another", DONE, r.t)
    r.run(request=N2, supervisor="sup-2")
    assert r.o.of("effects", N2) == r.o.of("effects") == ORDER and r.k.key == ("sup-2", N2)
    if rec is not None:
        assert json.loads((tmp_path / f"shutdown_progress.{N1}.json").read_text())["request"] == N1, "the former record is kept"
    r.start()
    for request in (N1, N2, N1):                             # late statuses of the former supervisor
        for _ in range(50):
            r.cycle(request=request, supervisor="sup-1" if request == N1 else "sup-2")
    assert len(r.o.calls) == 10 and r.k.key == ("sup-2", N2)


def test_another_request_during_a_sequence_waits_for_its_end(tmp_path):
    r = Rig(tmp_path, crash=(3, "after the effect"))
    r.run(1.0, until=sc.STOP_PI)
    r.run(request=N2, supervisor="sup-2")
    assert r.o.of("effects") == ORDER and r.o.of("calls", N2) == []
    r.cycle(request=N2, supervisor="sup-2")
    r.run(request=N2, supervisor="sup-2")
    assert r.o.of("effects", N2) == ORDER


@pytest.mark.parametrize("status", ["the same supervisor", "a restarted supervisor", "none"])
def test_a_joint_restart_goes_on_on_the_same_start_of_the_host(tmp_path, status):
    """The request holds for the whole start of the host: a coordinator that finds it unfinished does not wait for the supervisor to say it again."""
    r = Rig(tmp_path, crash=(3, "after the effect"))
    kw = {"the same supervisor": {}, "a restarted supervisor": dict(supervisor="sup-2"), "none": dict(request=0)}[status]
    r.run(0.3, until=sc.STOP_PI)
    r.run(**kw)
    assert r.o.of("effects") == ORDER and r.k.phase == sc.ENDED and r.k.clean


@pytest.mark.parametrize("ended", [True, False])
def test_after_another_start_of_the_host_only_a_request_begins_anything(tmp_path, ended):
    r = Rig(tmp_path, crash=None if ended else (4, "after the effect"))
    r.run(1.0 if not ended else 70.0, until=sc.ENDED if ended else sc.STOP_JETSON)
    before = list(r.o.calls)
    r.start_id = "boot-2"
    r.start()
    if not ended:
        assert r.k.phase == sc.NONE
    for _ in range(200):
        r.cycle(request=0)
    assert r.o.calls == before and r.k.phase == sc.NONE and r.k.notice == ""
    for _ in range(200):
        r.cycle()
    assert r.o.calls == before, "a late status about the shutdown of the former start"
    r.run(request=N2, supervisor="sup-2")
    assert r.o.of("effects", N2) == ORDER


def test_without_an_identity_of_the_start_an_unfinished_shutdown_needs_its_request(tmp_path):
    r = Rig(tmp_path, crash=(3, "after the effect"), start="")
    r.run(0.4, until=sc.STOP_PI, request=N1)
    n = len(r.o.calls)
    r.start()
    for _ in range(50):
        r.cycle(request=0)
    assert len(r.o.calls) == n
    r.run()
    assert r.o.of("effects") == ORDER, "asked again from the beginning under the same identity; the owners do nothing twice"


# ------------------------------------------------------------------------------------ the record itself
@pytest.mark.parametrize("disk", ["failing", "hanging"])
def test_a_record_that_is_not_written_delays_each_step_by_a_bound_and_is_said(tmp_path, disk):
    r = Rig(tmp_path, disk=disk)
    t = r.t
    r.run()
    assert r.o.of("calls") == ORDER and r.k.clean and r.t - t <= 5 * (sc.WRITE + 0.1) + 0.2
    assert [f for f in r.k.failures if f.startswith("record of progress")] == r.k.failures and len(r.k.failures) == 1
    r.disk = "good"
    r.start()
    r.run()
    assert r.o.of("effects") == ORDER and len(r.o.calls) == 10, "nothing was on record: all asked again, nothing done twice, by the owners' part of the contract"


@pytest.mark.parametrize("damage", [lambda x: x.replace(str(N1), str(N2)), lambda x: "{", lambda x: "[]", lambda x: ""])
def test_a_damaged_record_is_kept_aside_and_nothing_is_done_twice(tmp_path, damage):
    r = Rig(tmp_path).run()
    f = tmp_path / rec.FILE
    f.write_text(damage(f.read_text()))
    r.start()
    assert "not trusted" in r.problem and len(list(tmp_path.glob("*.unreadable-*"))) == 1 and not f.exists()
    r.run()
    assert r.o.of("effects") == ORDER and r.k.clean


def test_a_record_with_a_marker_and_no_flush_is_not_trusted():
    body = sc.Shutdown(3.0, key=("s", 1)).body()
    body["steps"] = {"2": {"state": "done", "attempts": 1}}
    with pytest.raises(ValueError, match="without a confirmed flush"):
        rec.parse(json.dumps({**body, "sha256": rec._digest(body)}))


def test_an_answer_that_comes_late_or_for_another_step_changes_nothing(tmp_path):
    r = Rig(tmp_path, Owners(silent=[1]))
    r.cycle()
    assert r.o.calls == [], "first the record says that it is about to be asked"
    r.cycle()
    assert r.o.of("calls") == [1]
    r.k.answer(sc.STOP_PI, r.k.key, True, [], r.t)
    r.k.answer(sc.FLUSH, ("sup-1", N2), True, [], r.t)
    assert not r.k.flushed and r.k.phase == sc.FLUSH
    r.run(11.0, until=sc.NOTIFY)
    r.k.answer(sc.FLUSH, r.k.key, True, [], r.t)
    r.run()
    assert not r.k.flushed and not r.k.clean


def test_the_writer_and_the_loader_do_not_wait_for_a_disk(tmp_path, monkeypatch):
    """The production object with its thread: `offer` returns at once, only the newest body is written, and a file that hangs is given up."""
    import os
    gate, real = threading.Event(), rec.os.fsync
    monkeypatch.setattr(rec.os, "fsync", lambda fd: (gate.wait(5.0), real(fd))[1])
    p, k = rec.Progress(tmp_path), sc.Shutdown(3.0, key=("s", N1))
    for n in range(1, 4):
        k.reason = str(n)
        p.offer(n, k.body())
    assert p.state()[0] == 0
    gate.set()
    for _ in range(500):
        if p.state()[0] == 3:
            break
        threading.Event().wait(0.01)
    assert p.state() == (3, "") and p.load(2.0)[0]["reason"] == "3"
    (tmp_path / rec.FILE).unlink()
    os.mkfifo(tmp_path / rec.FILE)
    body, why = p.load(0.1)
    assert body is None and "could not be read within" in why
    os.close(os.open(tmp_path / rec.FILE, os.O_RDWR | os.O_NONBLOCK))
