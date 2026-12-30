"""INC-5B2 regressions of INC5-F07 (#91; V2-SAF-022): a permission is valid from the time at which ALL its evidence is, in a new evaluation and in the snapshot that a
running process keeps.

`h1_*` failed on the unmodified code of 6dab631. One synthetic stage-v3 record goes through the production resolver at an injected time; the clock of the host is
not touched. `evaluate(…, "PHYSICAL")` is RECORD evaluation only: no process runs under this snapshot, and a nonphysical one refuses it."""

import datetime as dt
import importlib.util
import itertools
import os
from pathlib import Path

import pytest

from billiebot_common.config.resolver import ResolverInputs, resolve_configuration
from billiebot_safety import eligibility
from billiebot_safety import supervisor_core as core
from world import GW, MAN, NAV, World, configuration

T = dt.datetime(2027, 1, 10, 12, 0, tzinfo=dt.timezone.utc)
S = dt.timedelta(seconds=1)
RESOLVED: list[str] = []


def builders():
    """The file builders of billiebot_common's own tests."""
    env = os.environ.get("BILLIEBOT_CONFIG_ROOT")
    for p in ([Path(env)] if env else []) + list(Path(__file__).resolve().parents):
        if (path := p / "billiebot_ws/src/billiebot_common/test/conftest.py").is_file():
            spec = importlib.util.spec_from_file_location("billiebot_common_test_builders", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return p, mod
    raise RuntimeError("repository root not found (set BILLIEBOT_CONFIG_ROOT)")


@pytest.fixture(scope="module")
def judged(tmp_path_factory):
    """(record accepted at, calibration accepted at, override created at) -> evaluation at a time -> qualification status."""
    import shutil
    repo, bc = builders()
    root = tmp_path_factory.mktemp("root")
    for rel in bc.COPIED:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / rel, root / rel)
    bc.dump(root / bc.SAFETY, bc.v2_file("safety_timing", bc.SAFETY_VALUES))
    bc.dump(root / bc.ENVELOPES, bc.v2_file("motion_envelopes", bc.ENVELOPE_VALUES))
    bc.add_policy_owner(root)
    n = itertools.count()

    def make(record="2027-01-09T00:00:00Z", calibration="2027-01-10T12:00:00Z", created=None):
        d = root / f"case{next(n)}"
        d.mkdir()
        entries = {k: dict(v) for k, v in bc.QUALIFIED_ACCEPTED.items()}
        entries["power.battery_divider_ratio"]["accepted_utc"] = calibration                # the latest of several
        kw = dict(accepted=bc.accepted_file(d, entries), firmware_identity=bc.FIRMWARE_RUNNING, hardware_identity=bc.HARDWARE_RUNNING)
        if created is not None:
            kw["override"] = bc.override_file(d, {"drive.wheel_radius": bc.ovr_rec(0.0345, expires="2027-02-01T00:00:00Z", created_utc=created)})
        msha = resolve_configuration(ResolverInputs(root, now=T + 3600 * S, **kw)).identity["motion_relevant_sha256"]
        changes = bc.qualified_changes(msha, bc.sha256(kw["accepted"]))
        activities = [bc.motor_entry("CB-6"), bc.entry("CB-2", bc.BASIC)]
        doc = bc.pqr_doc(**{**changes, "authorized_commissioning_activities": activities,
                            **({"calibration_status__override_permitted": {"drive.wheel_radius": True}} if created else {})})
        doc["identity"]["date"] = "2027-01-08T00:00:00Z"
        path = bc.pqr_file(d / "pqr.yaml", doc)
        bc.pqr_file(path, doc, bc.history_doc(doc["identity"], bc.sha256(path), accepted_utc=record))

        def at(now):
            ident = resolve_configuration(ResolverInputs(root, pqr=path, now=now, **kw)).identity
            RESOLVED.append(ident["configuration_sha256"])
            return ident
        return at
    return make


@pytest.fixture(autouse=True)
def evidence(record_property):
    """The configuration whose record the test had evaluated last."""
    RESOLVED.clear()
    yield
    record_property("configuration_identity", RESOLVED[-1] if RESOLVED else "NOT_APPLICABLE: no configuration was resolved")


def fresh(ident):
    q = ident["status"]["qualification"]
    return q["manual_authorized"], q["mission_authorized"]


def cached(ident, now):
    e = eligibility.evaluate(ident, "PHYSICAL")
    return tuple(not e.problems(s, now.timestamp()) for s in (MAN, NAV))


def test_h1_the_cached_evaluation_agrees_with_a_new_one_before_the_calibration(judged):
    """The reported case: calibration accepted at T, resolved at T, the clock set back by one second."""
    at = judged()
    ident = at(T)
    assert fresh(ident) == cached(ident, T) == (True, True) and ident["status"]["qualification"]["authorized_activities"] == ["CB-6", "CB-2"]
    before = at(T - S)
    q = before["status"]["qualification"]
    assert fresh(before) == (False, False) and q["authorized_activities"] == ["CB-2"]
    assert all(q["modes"][m]["unmet"] == ["accepted_calibration_record"] for m in ("manual", "mission"))
    assert cached(ident, T - S) == (False, False), "a snapshot of T, used at T - 1 s"


@pytest.mark.parametrize("record, calibration, created, limit", [
    ("2027-01-09T00:00:00Z", "2027-01-10T12:00:00Z", None, T),                                    # the calibration is the latest
    ("2027-01-10T12:00:00Z", "2027-01-05T00:00:00Z", None, T),                                    # the record is
    ("2027-01-09T00:00:00Z", "2027-01-05T00:00:00Z", "2027-01-10T12:00:00Z", T),                  # a permitted override is
    ("2027-01-10T12:00:00Z", "2027-01-10T12:00:00Z", None, T),
    ("2027-01-09T00:00:00Z", "2027-01-10T14:00:00+02:00", None, T), ("2027-01-10T07:00:00-05:00", "2027-01-10T01:30:00-05:30", None, T),
    ("2027-01-09T00:00:00Z", "2027-01-10T23:59:59+13:00", None, T - 3601 * S)],
    ids=["calibration", "record", "override", "both", "+02:00", "-05:00", "+13:00"])
def test_h1_fresh_and_cached_agree_around_every_limit(judged, record, calibration, created, limit):
    at = judged(record, calibration, created)
    ident = at(T + 60 * S)
    for d in (-86400, -1, 0, 1, 30):
        now = limit + d * S
        want = (d >= 0,) * 2
        if created and d < 0:
            with pytest.raises(ValueError, match="lies in the future"):
                at(now)                                      # the resolver gives no snapshot at all
        else:
            assert fresh(at(now)) == want, (d, "resolver")
        assert cached(ident, now) == want, (d, "cached")


def under(tmp_path, ident, wall):
    """A supervisor of the unit tests with the eligibility of this snapshot. Its wall clock starts so that `wall` is 60 s ahead."""
    e = eligibility.evaluate(ident, "PHYSICAL")
    e = eligibility.Eligibility(**{**e.__dict__, "map_ids": ("map-1",)})
    w = World(tmp_path, configuration(eligibility=e))
    w.wall0 = wall.timestamp() + 60.0 - w.t
    return w


@pytest.mark.parametrize("source", [NAV, MAN])
def test_h1_a_clock_set_back_withdraws_and_grants_nothing_until_it_is_valid_again(judged, tmp_path, source):
    """C6 of the supervisor under authority: class B, no latch; a new request is refused before T and accepted from T on."""
    w = under(tmp_path, judged()(T), T).moving(source)
    back = w.wall0 + w.t - T.timestamp() + 1.0               # the clock now reads T - 1 s
    w.wall0 -= back
    w.run(0.11)
    assert not w.s.authorized and w.s.stop.codes == ["CND-CFG-MISSING"] and not w.s.state.latches
    granted, why = w.request(source)
    assert not granted and any(x.startswith("C6") and "calibration" in x for x in why), why
    w.wall0 += 5.0
    w.run(9.0)                                               # the watchdogs of the evidence have seen both steps of the clock
    assert w.request(source) == (True, []) and w.s.mode in (core.MANUAL, core.MISSION)


def test_a_clock_that_goes_forward_and_the_operator_stop_are_untouched(judged, tmp_path):
    w = under(tmp_path, judged()(T), T).moving(MAN)
    w.s.request_stop(GW, "test", "", w.t)
    assert not w.s.authorized and w.s.stop.codes == [core.FLT_STOP]


def test_an_authorizing_snapshot_without_its_date_is_refused(judged):
    ident = judged()(T)
    ident["status"]["qualification"].pop("mode_valid_from_utc", None)
    assert cached(ident, T + 3600 * S) == (False, False)
