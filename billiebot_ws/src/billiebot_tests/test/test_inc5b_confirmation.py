"""The harness's check of a confirmed standstill (Chain.confirmed, INC4B-F03) for a supervisor that the test holds up: the age of the two measurements counts when
the supervisor decides, and what waited is dated to the beginning of the gap. Synthetic messages; no process runs."""

import json
from types import SimpleNamespace as N

import pytest

from billiebot_tests.e2_harness.chain import Chain

T0 = 1000.0


def stamp(t):
    return N(sec=int(t), nanosec=int(round((t % 1) * 1e9)))


def confirmed(held_up, *, status, decided, sample, still=0.36, missing=None):
    """The driver measures every 33 ms and is at rest from `still` on. The supervisor decides at `decided`, publishes at `status` and dates the second measurement
    to `sample`."""
    base = [N(header=N(stamp=stamp(T0 + 0.033 * k)), measured_valid=True, measured_cpf=[0.0, 0.0] if 0.033 * k >= still else [9.0, 9.0], instance_id="d",
              status_sequence=k, rejected_samples=0, resets_detected=0) for k in range(90) if k != missing]
    states = [N(header=N(stamp=stamp(T0 - 0.1)), instance_id="s", stop_evidence=N(revoked_at=stamp(0), authorization_revoked=False)),
              N(header=N(stamp=stamp(T0 + status)), instance_id="s", stop_evidence=N(
                  revoked_at=stamp(T0), authorization_revoked=True, measured_cessation=2, CESSATION_CONFIRMED=2, cessation_delay=sample))]
    c = Chain.__new__(Chain)
    c.clock = (900.0, 900.0)
    c.up = N(seen={"/safety/status": [(0.0, m) for m in states], "/base/status": [(0.0, m) for m in base]})
    line = json.dumps({"monotonic": T0 + decided - 900.0, "decision": "measured wheel cessation confirmed 0.400 s after the revocation"})
    c.procs = N(processes=[N(name="supervisor1", output=lambda: "[INFO] " + line)])
    return c.confirmed(T0, T0 + 3.0, held_up)["supervisor_result"] == "confirmed"


@pytest.mark.parametrize("held_up", [False, True])
def test_a_status_that_leaves_with_the_decision_is_judged_as_before(held_up):
    assert confirmed(held_up, status=0.45, decided=0.44, sample=0.429)


@pytest.mark.parametrize("sample", [0.429, 0.41, 0.37], ids=["dated as measured", "dated earlier", "dated to the gap"])
def test_a_late_status_is_judged_at_the_decision(sample):
    late = dict(status=1.23, decided=0.82, sample=sample)
    assert confirmed(True, **late)
    with pytest.raises(AssertionError, match="without two adjoining"):
        confirmed(False, **late)


@pytest.mark.parametrize("change", [dict(decided=0.44, sample=0.60), dict(decided=0.44, still=0.5), dict(decided=0.44, missing=12), dict(status=2.99, decided=2.98, still=2.96)],
                         ids=["dated later than measured", "still turning", "a status is missing", "one measurement"])
def test_nothing_else_is_excused(change):
    with pytest.raises(AssertionError, match="without two adjoining"):
        confirmed(True, **{**dict(status=1.23, sample=0.429), **change})
