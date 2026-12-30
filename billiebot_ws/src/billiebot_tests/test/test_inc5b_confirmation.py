"""The harness's check of a confirmed standstill (Chain.confirmed, INC4B-F03) for a supervisor that the test holds up: the age of the two measurements counts when
the supervisor decides, and what waited is dated to the beginning of the gap. Synthetic messages; no process runs.

INC-5B2 (INC5B2-V01): the log of the synthetic supervisor now has the revocation and the delay it publishes, as the real one does, and the record of what the supervisor
was given; a date that is earlier than the measurement needs that record."""

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace as N

import pytest

from billiebot_tests.e2_harness.chain import Chain

T0, EPOCH = 1000.0, 900.0
PERIOD = 0.033


def stamp(t):
    ns = round(t * 1e9)
    return N(sec=ns // 10**9, nanosec=ns % 10**9)


def scene(held_up=True, *, status=1.23, decided=0.82, sample=0.429, still=0.36, missing=None, base=None, log=None, watched=None, revoked=0.0, logs=None, instance="s"):
    """The driver measures every 33 ms and is at rest from `still` on. The supervisor decides at `decided`, publishes at `status` and dates the second measurement
    to `sample`. base: changes of single statuses {sequence: fields}; log: its rows [(t, text)] instead of the usual ones; logs: those of several processes;
    watched: the record of watch_wheels. Returns what Chain.confirmed says. All times from T0."""
    rows = [N(header=N(stamp=stamp(T0 + PERIOD * k)), measured_valid=True, measured_cpf=[0.0, 0.0] if PERIOD * k >= still else [9.0, 9.0], instance_id="d",
              status_sequence=k, rejected_samples=0, resets_detected=0) for k in range(90) if k != missing]
    for m in rows:
        vars(m).update((base or {}).get(m.status_sequence, {}))
    states = [N(header=N(stamp=stamp(T0 - 0.1)), instance_id="s", stop_evidence=N(revoked_at=stamp(0), authorization_revoked=False)),
              N(header=N(stamp=stamp(T0 + status)), instance_id=instance, stop_evidence=N(
                  revoked_at=stamp(T0 + revoked), authorization_revoked=True, measured_cessation=2, CESSATION_CONFIRMED=2, cessation_delay=sample - revoked))]
    c = Chain.__new__(Chain)
    c.clock = (EPOCH, EPOCH)
    c.up = N(seen={"/safety/status": [(0.0, m) for m in states], "/base/status": [(0.0, m) for m in rows]})
    usual = [(revoked, "authority ended: test"), (decided, f"measured wheel cessation confirmed {sample - revoked:.3f} s after the revocation")]
    text = ["\n".join("[INFO] " + json.dumps({"monotonic": round(T0 + t - EPOCH, 6), "decision": x}) for t, x in p) for p in (logs or [log or usual])]
    c.procs = N(processes=[N(name=f"supervisor{k + 1}", output=lambda x=x: x) for k, x in enumerate(text)])
    with tempfile.TemporaryDirectory() as d:
        c.run_dir = Path(d)
        if watched is not None:
            (c.run_dir / "supervisor-host").mkdir()
            (c.run_dir / "supervisor-host" / "host-1.jsonl").write_text("\n".join(json.dumps({"t": 0.0, "wheels": w}) for w in watched))
        return c.confirmed(T0, T0 + 3.0, held_up)


def waiting(decided, began, received, first=0, age=0.0013, **change):
    """What `watch_wheels` records of a loop that stood from `began` to `decided`: the statuses `received` waited, and the earlier ones from `first` on did not. The age a
    driver states varies a little, so that two that waited have two dates."""
    out, now = [], T0 - EPOCH
    for k in [*range(first, received[0]), *received]:
        waited = k in received
        t = decided - 1e-4 * (received[-1] - k) if waited else PERIOD * k + 0.003
        held = t - began if waited else 0.0
        a = age - 1e-4 * (k - received[0]) if waited else age
        latency = t - PERIOD * k
        out.append({"t": now + t, "instance": "d", "sequence": k, "stamp": T0 + PERIOD * k, "age": a, "latency": latency, "held": held, "moving": False,
                    "taken": True, "at": now + t - max(a + held, latency), "ticks": [now + began - 0.05, now + began], "gap": 0.15})
    out[-1].update(change)
    return out


def confirmed(held_up, **kw):
    return scene(held_up, **kw)["supervisor_result"] == "confirmed"


@pytest.mark.parametrize("held_up", [False, True])
def test_a_status_that_leaves_with_the_decision_is_judged_as_before(held_up):
    assert confirmed(held_up, status=0.45, decided=0.44, sample=0.429)


@pytest.mark.parametrize("sample", [0.429, 0.4257], ids=["dated as measured", "dated to the gap"])
def test_a_late_status_is_judged_at_the_decision(sample):
    late = dict(status=1.23, decided=0.82, sample=sample)
    if sample != 0.429:                                      # two statuses waited since 0.427 s
        late["watched"] = waiting(0.82, 0.4269, [23, 24])
        late["sample"] = late["watched"][-1]["at"] - (T0 - EPOCH)
    assert confirmed(True, **late)
    with pytest.raises(AssertionError, match="without two adjoining"):
        confirmed(False, **late)


@pytest.mark.parametrize("change", [dict(decided=0.44, sample=0.60), dict(decided=0.44, still=0.5), dict(decided=0.44, missing=12), dict(status=2.99, decided=2.98, still=2.96)],
                         ids=["dated later than measured", "still turning", "a status is missing", "one measurement"])
def test_nothing_else_is_excused(change):
    with pytest.raises(AssertionError, match="without two adjoining"):
        confirmed(True, **{**dict(status=1.23, sample=0.429), **change})
