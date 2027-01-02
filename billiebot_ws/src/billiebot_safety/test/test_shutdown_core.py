"""E1: order, bounds and truthfulness of the software shutdown (V2-PWR-011, V2-OPS-008; IG-024). No host is involved."""

import pytest

from billiebot_safety import shutdown_core as sc

KEY = ("sup", 1)
READY = sc.Stop(True, True)
ORDER = [sc.FLUSH, sc.MARKER, sc.NOTIFY, sc.STOP_PI, sc.STOP_JETSON]


def drive(answers=None, stop=READY, dt=0.05, limit=120.0):
    """Runs a request to its end. answers: {phase: True | (False, reason) | None (silent)}; default: every owner completes at once."""
    s, asked, t = sc.Shutdown(3.0), [], 0.0
    s.on_status(*KEY, "test", stop, t)
    while s.phase != sc.ENDED and t < limit:
        p = s.step(t)
        if p is not None:
            asked.append((p, t, s.notice))
            a = (answers or {}).get(p, True)
            if a is not None:
                s.answer(p, KEY, a is True, [] if a is True else [a[1]], t)
        t += dt
    assert s.phase == sc.ENDED
    return s, asked, t


def test_the_order_and_the_complete_result():
    s, asked, _ = drive()
    assert [p for p, *_ in asked] == ORDER and (s.flushed, s.clean, s.notified, s.failures) == (True, True, True, [])
    assert all(sc.NOTICE in text for _, _, text in asked) and sc.NOTICE == "The battery bus remains energized"
    assert s.step(1e6) is None, "each owner is asked once"


@pytest.mark.parametrize("phase", ORDER)
@pytest.mark.parametrize("how", ["refused", "silent"])
def test_a_step_that_fails_is_never_success_and_the_rest_still_runs(phase, how):
    s, asked, _ = drive({phase: None if how == "silent" else (False, "disk full")})
    order = [p for p, *_ in asked]
    assert order == [p for p in ORDER if not (phase == sc.FLUSH and p == sc.MARKER)]
    assert s.flushed is (phase != sc.FLUSH) and s.clean is (phase not in (sc.FLUSH, sc.MARKER)) and s.notified is (phase != sc.NOTIFY)
    assert s.failures[0] == f"{sc.NAMES[phase]}: {'no answer in time' if how == 'silent' else 'disk full'}"
    assert any(sc.NAMES[sc.MARKER] in f for f in s.failures) is (phase in (sc.FLUSH, sc.MARKER))
    if phase in (sc.FLUSH, sc.MARKER):
        assert "was not confirmed" in dict((p, x) for p, _, x in asked)[sc.NOTIFY]
    if how == "silent":
        at = {p: t for p, t, _ in asked}
        end = next((t for p, t, _ in asked if t > at[phase]), None)
        assert end is None or sc.BOUND[phase] <= end - at[phase] <= sc.BOUND[phase] + 0.11


def test_everything_silent_is_bounded():
    s, _, t = drive(dict.fromkeys(ORDER))
    assert not (s.flushed or s.clean or s.notified) and len(s.failures) == 5
    assert t <= sum(sc.BOUND.values()) - sc.BOUND[sc.MARKER] + 0.5


def test_a_late_answer_changes_nothing():
    s = sc.Shutdown(3.0)
    s.on_status(*KEY, "test", READY, 0.0)
    assert s.step(0.0) == sc.FLUSH
    s.answer(sc.FLUSH, KEY, True, [], sc.BOUND[sc.FLUSH])
    assert not s.flushed and s.phase == sc.NOTIFY
    assert s.step(10.0) == sc.NOTIFY
    s.answer(sc.FLUSH, KEY, True, [], 10.1)
    s.answer(sc.NOTIFY, ("sup", 2), True, [], 10.1)
    assert not s.flushed and not s.notified and s.phase == sc.NOTIFY


@pytest.mark.parametrize("stop, end, failure", [
    (sc.Stop(False, False), 4.0, "not confirmed in time"), (sc.Stop(True, False), 4.0, "not confirmed in time"),
    (sc.Stop(True, True, ("the wheels were still measured moving",)), 0.0, "moving"), (READY, 0.0, None)])
def test_records_are_flushed_only_after_the_end_of_motion_or_the_bounded_wait(stop, end, failure):
    s, asked, _ = drive(stop=stop)
    assert asked[0][0] == sc.FLUSH and asked[0][1] == pytest.approx(end, abs=0.051)
    assert (s.failures == []) if failure is None else (failure in s.failures[0])


def test_the_wait_ends_when_the_supervisor_reports_the_stop():
    s = sc.Shutdown(3.0)
    s.on_status(*KEY, "test", sc.Stop(True, False), 0.0)
    assert s.step(1.0) is None
    s.on_status(*KEY, "test", READY, 1.0)
    assert s.step(1.01) == sc.FLUSH and s.failures == []


def test_nothing_happens_without_a_request_and_a_repeated_one_is_the_same():
    s = sc.Shutdown(3.0)
    s.on_status("sup", 0, "", READY, 0.0)
    s.on_status("", 1, "", READY, 0.0)
    assert s.phase == sc.NONE and s.step(100.0) is None and s.notice == ""
    s.on_status(*KEY, "test", READY, 0.0)
    assert s.step(0.0) == sc.FLUSH
    s.on_status(*KEY, "test", READY, 0.1)
    s.on_status("restarted", 1, "again", READY, 0.2)
    assert s.key == KEY and s.phase == sc.FLUSH and s.step(0.3) is None


def test_after_the_end_only_another_request_begins_again():
    s, _, t = drive({sc.STOP_JETSON: (False, "refused")})
    s.on_status(*KEY, "test", READY, t)
    assert s.phase == sc.ENDED
    s.on_status("restarted", 1, "again", READY, t)
    assert s.phase == sc.ENDED and s.step(t) is None, "the supervisor was restarted: the same request (INC-5B2, INC5-F04; until then it began again)"
    s.on_status("restarted", 2, "again", READY, t)
    assert s.phase == sc.WAIT and s.failures == [] and not s.clean


def test_no_text_claims_that_power_is_off():
    s, _, _ = drive(dict.fromkeys(ORDER))
    text = " ".join([s.notice, *s.failures, *(x for _, x in s.log)]).lower()
    assert not any(w in text for w in ("de-energized", "power off", "powered off", "disconnected", "isolated", "safe to"))
