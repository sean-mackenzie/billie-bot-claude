"""INC-5B2 regressions of INC5B2-V01 (#71, #91): the check of a confirmed standstill accepts only the measurements that the supervisor decided on.

`h1_*` failed on the unmodified harness of 6dab631, which accepted the claim. The valid controls of test_inc5b_confirmation pass there too; the
other tests here read what H1 does not state, so that their failure there reproduces nothing. Synthetic messages; no process runs."""

import math

import pytest

from test_inc5b_confirmation import EPOCH, PERIOD, T0, scene, waiting

NOW = T0 - EPOCH
CONFIRMED = "measured wheel cessation confirmed {:.3f} s after the revocation"
END, GRANT = "authority ended: test", "authorized: MANUAL"


def rejected(*a, **kw):
    with pytest.raises(AssertionError, match="without two adjoining"):
        scene(*a, **kw)


# ------------------------------------------------------------------ the reported cases
@pytest.mark.parametrize("sample", [0.010, 0.0, -0.100], ids=["10 ms after", "at the revocation", "100 ms before"])
def test_h1_a_measurement_from_before_the_standstill_is_no_evidence(sample):
    """status 1.23 s, decided at 0.82 s, wheels at rest from 0.36 s: any later pair was accepted for it."""
    rejected(True, sample=sample)


def test_the_valid_control():
    """The date is that of a measurement, the second of a pair that was current at the decision. That nothing was adjusted is not shown without the record."""
    r = scene(True, sample=0.429)
    assert r["supervisor_result"] == "confirmed" and r["supervisor_pair"] == [12, 13] and r["supervisor_adjustment"] is None
    assert r["supervisor_decided"] == pytest.approx(0.82) and r["supervisor_publication_latency"] == pytest.approx(0.41)


# ------------------------------------------------------------------ the adjustment of the receipt time
def held(**change):
    """Five statuses waited since 0.6444 s in a loop that went on at 0.82 s. The last was measured at 0.792 s and is dated to 0.6435 s, midway between two measurements."""
    w = waiting(0.82, 0.6444, [20, 21, 22, 23, 24], first=17)
    return dict(sample=w[-1]["at"] - NOW, watched=[*w[:-1], {**w[-1], **change}])


def test_a_date_moved_to_the_beginning_of_the_gap_is_recomputed():
    r = scene(True, **held())
    assert r["supervisor_result"] == "confirmed" and r["supervisor_pair"] == [23, 24]
    assert r["supervisor_adjustment"] == pytest.approx(0.792 - 0.6435, abs=1e-6)


def test_h1_without_the_record_the_association_is_reported_as_not_verifiable():
    r = scene(True, sample=held()["sample"])
    assert r["supervisor_result"].startswith("unverifiable: ") and "not on record" in r["supervisor_result"]


@pytest.mark.parametrize("what", ["no gap", "another date", "more than waited", "not taken", "another stamp", "not the decision", "another measurement", "not recorded"])
def test_h1_an_adjustment_that_the_supervisor_did_not_make_is_refused(what):
    kw = held()
    w, last = kw["watched"], kw["watched"][-1]
    if what == "no gap":
        last["ticks"] = [NOW + 0.6444, NOW + 0.70, NOW + 0.75, NOW + 0.80]
    elif what == "another date":
        last["at"] -= 0.05
        kw["sample"] -= 0.05
    elif what == "more than waited":
        last["held"] += 0.1
        last["at"] -= 0.1
        kw["sample"] -= 0.1
    elif what == "not taken":
        w[-2]["taken"] = False
    elif what == "another stamp":
        w[-2]["stamp"] += 0.02
    elif what == "not the decision":
        kw["decided"] = 0.90
        w.append({**last, "sequence": 27, "stamp": T0 + 27 * PERIOD, "t": NOW + 0.90, "held": 0.0, "latency": 0.9 - 27 * PERIOD, "at": NOW + 27 * PERIOD})
    elif what == "another measurement":
        last["sequence"], last["stamp"] = 60, T0 + 60 * PERIOD
    else:
        del w[-2]
    rejected(True, **kw)


def test_h1_the_first_measurement_counts_from_the_revocation_by_the_supervisors_own_date():
    """The loop stood since 5 ms after the revocation, so that nothing shows that the first measurement is later than that."""
    w = waiting(0.45, 0.005, [12, 13], age=0.0)
    w[-1]["age"], w[-1]["at"] = 0.0, NOW + 0.45 - w[-1]["held"]
    w[-1]["held"] = w[-1]["held"] - 0.01
    w[-1]["at"] += 0.01
    w[-1]["ticks"] = [NOW - 0.05, NOW + 0.015]
    rejected(True, status=0.5, decided=0.45, sample=0.015, watched=w)


# ------------------------------------------------------------------ the decision and its revocation
@pytest.mark.parametrize("log", [
    [(0.0, END)],
    [(0.0, END), (0.82, CONFIRMED.format(0.300))],
    [(0.0, END), (0.70, GRANT), (0.75, END), (0.82, CONFIRMED.format(0.429))],
    [(-0.9, END), (-0.5, CONFIRMED.format(0.429)), (-0.3, GRANT), (0.0, END)],
    [(0.0, END), (1.60, CONFIRMED.format(0.429))]],
    ids=["no decision", "another delay", "of a later stop", "of an earlier stop", "after the status"])
def test_h1_the_decision_belongs_to_this_revocation(log):
    if log[-1][0] == 1.60:                                   # H1 finds none before the status and ends with another error
        log = [(0.5, CONFIRMED.format(0.2)), *log]
    rejected(True, sample=0.429, log=sorted(log))


@pytest.mark.parametrize("logs", [
    [[(0.1, END), (0.82, CONFIRMED.format(0.429))]],
    [[(0.0, END), (0.82, CONFIRMED.format(0.429))], [(0.001, END), (0.82, CONFIRMED.format(0.429))]]], ids=["none", "two"])
def test_h1_without_exactly_one_supervisor_for_the_revocation_it_is_not_verifiable(logs):
    r = scene(True, sample=0.429, logs=logs)
    assert r["supervisor_result"].startswith("unverifiable: ")


def test_the_decision_of_another_process_is_not_taken():
    """An earlier supervisor confirmed another stop; only the one whose log has this revocation counts."""
    r = scene(True, sample=0.429, logs=[[(-2.0, END), (-1.5, CONFIRMED.format(0.5))], [(0.0, END), (0.82, CONFIRMED.format(0.429))]])
    assert r["supervisor_result"] == "confirmed" and r["supervisor_decided"] == pytest.approx(0.82)


def test_a_status_of_another_supervisor_is_not_the_one_asked_for():
    assert scene(True, sample=0.429, instance="other")["supervisor_result"].startswith("unavailable")


# ------------------------------------------------------------------ the two measurements
@pytest.mark.parametrize("base", [{12: dict(rejected_samples=1)}, {13: dict(resets_detected=1)}, {13: dict(instance_id="e")}, {12: dict(measured_cpf=[0.0, 1.0])},
                                  {12: dict(measured_cpf=[math.nan, 0.0])}, {13: dict(measured_valid=False)}],
                         ids=["rejected sample", "reset", "another driver", "motion", "not a number", "no measurement"])
def test_h1_each_property_of_the_pair_counts(base):
    """The pair 12, 13 is the one dated 0.429 s. H1 took any later one instead."""
    rejected(False, status=0.45, decided=0.44, sample=0.429, base=base)
    r = None
    try:
        r = scene(True, sample=0.429, base=base)
    except AssertionError as e:
        assert "without two adjoining" in str(e)
    assert r is None or r["supervisor_result"].startswith("unverifiable: "), r


def test_a_missed_poll_between_them_hides_nothing():
    r = scene(True, sample=0.462, base={13: dict(measured_valid=False, measured_cpf=[math.nan, math.nan])})
    assert r["supervisor_result"] == "confirmed" and r["supervisor_pair"] == [12, 14]


def test_h1_a_pair_that_was_too_old_at_the_decision_is_no_evidence():
    """Decided at 0.95 s: the first of the pair 12, 13 was measured at 0.396 s."""
    r = None
    try:
        r = scene(True, decided=0.95, sample=0.429)
    except AssertionError as e:
        assert "without two adjoining" in str(e)
    assert r is None or r["supervisor_result"].startswith("unverifiable: "), r


@pytest.mark.parametrize("sample", [math.nan, math.inf])
def test_a_delay_that_is_no_number_is_refused(sample):
    rejected(True, sample=sample, log=[(0.0, END), (0.82, CONFIRMED.format(0.429))])
