"""Tests of the per-SVO evidence report (tools/ci/svo_report.py). Synthetic JUnit, raw evidence,
matrix and map fixtures only; one test also checks the real map against the real §32.4 matrix.

INC2-F01 regression and mutation tests: every required case is evaluated on its own; overlapping
selectors count a test once; a claim requiring E1 and E2 cannot pass on one; evidence identity is
validated against the raw evidence of this run; CI identity is mandatory with --require-ci-identity.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import svo_report as R  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
HEAD = "| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |"
SHA_A, SHA_B, SHA_S = "a" * 64, "b" * 64, "5" * 64
NA = "NOT_APPLICABLE: synthetic unit test"


def matrix_text(rows):
    body = "\n".join(f"| {req} | objective {req} | T | {env} | — | criterion | None | NI / NV | All |" for req, env in rows)
    return f"intro\n### 32.4 Requirements verification matrix\n\n{HEAD}\n|---|\n{body}\n\n### 32.5 Next\n| V2-ZZZ-001 | x |\n"


ROWS = [("V2-SIM-001", "E1, E2"), ("V2-SIM-005", "E1, E2"), ("V2-DEP-007", "E2"), ("V2-PER-001", "E2, E5")]


def junit(path: Path, cases, timestamp="2027-01-10T12:00:00"):
    xs = []
    for cls, name, outcome, props in cases:
        inner = "".join(f'<property name="{k}" value="{v}"/>' for k, v in props.items())
        inner = f"<properties>{inner}</properties>" if inner else ""
        inner += {"failed": "<failure message='x'/>", "error": "<error message='x'/>",
                  "skipped": "<skipped message='why'/>"}.get(outcome, "")
        xs.append(f'<testcase classname="{cls}" name="{name}" time="0.1">{inner}</testcase>')
    path.write_text(f'<testsuites><testsuite name="pytest" timestamp="{timestamp}">{"".join(xs)}</testsuite></testsuites>')
    return path


NO_ID = "NOT_APPLICABLE: synthetic result observes no runtime identity"


def E2(name, outcome="passed", raw=True, scenario=None, identities=(), write=None, extra_artifacts=(), **kw):
    """An E2 result (as the E2 conftest records it) and the raw evidence to create for it. `identities`:
    (host, configuration identity, data source) observed and declared; `write`: the hosts whose artifact
    is actually written (default all declared); `extra_artifacts`: (file, document) written undeclared."""
    declared = ";".join(f"{h}={h}-identity.json" for h, _, _ in identities) if identities else NO_ID
    props = {"environment": "E2", "data_source": "MOCK", "data_source_basis": "harness label",
             "configuration_identity": SHA_A, "raw_ref": f"runs/{name}", "run_id": "r1",
             "runtime_identity_artifacts": declared, **kw}
    return {"case": ("e2.test_b", name, outcome, props), "raw": raw, "scenario": scenario, "identities": identities,
            "write": write, "extra": extra_artifacts}


def identity_doc(host, cfg=SHA_A, ds="MOCK"):
    return {"format": R.RUNTIME_IDENTITY_FORMAT, "host": host, "data_source": ds,
            "elements": {"configuration_identity": {"status": "ESTABLISHED", "value": cfg}}}


def write_raw(out: Path, e2case: dict) -> None:
    props = e2case["case"][3]
    if not e2case["raw"] or "raw_ref" not in props:
        return
    run = out / props["raw_ref"]
    run.mkdir(parents=True, exist_ok=True)
    (run / "evidence.json").write_text(json.dumps(props, sort_keys=True))
    if e2case["scenario"]:
        (run / "motor").mkdir(exist_ok=True)
        (run / "motor" / "summary.json").write_text(json.dumps({"scenario": e2case["scenario"]}))
    for host, cfg, ds in e2case["identities"]:
        if e2case["write"] is None or host in e2case["write"]:
            (run / f"{host}-identity.json").write_text(json.dumps(identity_doc(host, cfg, ds)))
    for rel, doc in e2case["extra"]:
        (run / rel).parent.mkdir(parents=True, exist_ok=True)
        (run / rel).write_text(doc if isinstance(doc, str) else json.dumps(doc))


E1_DEFAULT = [("pkg.test.test_a", "test_one", "passed", {}), ("pkg.test.test_a", "test_two[1]", "passed", {}),
              ("pkg.test.test_a", "test_two[2]", "passed", {})]


def claims_default():
    return [
        {"svo": "SVO-SIM-005", "issues": [102], "scope": "complete", "statement": "s",
         "required_environments": ["E1", "E2"], "outstanding_environments": [],
         "tests": [{"tier": "E1", "module": "pkg.test.test_a", "configuration": NA}, {"tier": "E2", "module": "e2.test_b"}]},
        {"svo": "SVO-DEP-007", "issues": [98], "scope": "partial", "statement": "s",
         "required_environments": ["E2"], "outstanding_environments": [],
         "tests": [{"tier": "E2", "module": "e2.test_b", "cases": ["test_flag*"]},
                   {"tier": "E1", "module": "pkg.test.test_a", "cases": ["test_one"], "supporting": True,
                    "configuration": NA}]},
        {"svo": "SVO-PER-001", "issues": [98], "scope": "outstanding", "statement": "s", "outstanding": "INC-8",
         "required_environments": [], "outstanding_environments": ["E2", "E5"],
         "tests": [{"tier": "E1", "module": "pkg.test.test_a", "cases": ["test_one"], "configuration": NA}]},
    ]


def stamp_doc(commit="c" * 40):
    return {"format": "billiebot.build_stamp/1", "stamped_at": "2027-01-10T12:00:00+00:00", "detached": True,
            "shallow": True, "git_version": "git version 2",
            "repository_commit": {"status": "ESTABLISHED", "value": commit, "detail": ""},
            "repository_tag": {"status": "NOT_ESTABLISHED", "value": "", "detail": "shallow"},
            "source_tree_state": {"status": "ESTABLISHED", "value": "clean", "detail": ""}}


IMAGE = {"image": {"id": "sha256:" + "1" * 64, "architecture": "amd64"}, "container": {}, "runner": {}}
CONFIG = {"configuration_sha256": SHA_A, "shared_sha256": SHA_A, "host_sha256": SHA_A, "motion_relevant_sha256": SHA_A,
          "shared": {"cad_baseline": {"tag": "t"}, "accepted_calibration": {"status": "NOT_PRESENT"}},
          "status": {"qualification": {"record_status": "RECORD_NOT_ESTABLISHED"}}}


def make_inputs(tmp_path, *, e1=None, e2=None, claims=None, rows=ROWS, matrix_rows=None, e2env=True, stamp=True,
          map_format=R.MAP_FORMAT, image=None, config=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    repo = tmp_path / "repo"
    (repo / "docs/design").mkdir(parents=True)
    (repo / R.DESIGN).write_text(matrix_text(rows))
    (repo / "tools/ci").mkdir(parents=True)
    claims = claims if claims is not None else claims_default()
    (repo / R.MAP).write_text(yaml.safe_dump({"format": map_format, "matrix": {"rows": matrix_rows or len(rows)},
                                              "claims": claims}))
    build = tmp_path / "build"
    (build / "pkg").mkdir(parents=True)
    junit(build / "pkg" / "pytest.xml", e1 if e1 is not None else E1_DEFAULT)
    out = tmp_path / "e2out"
    out.mkdir()
    e2 = e2 if e2 is not None else [E2("test_flag_modified"), E2("test_other")]
    for c in e2:
        write_raw(out, c)
    e2f = junit(out / "junit-e2.xml", [c["case"] for c in e2])
    args = ["--repo", str(repo), "--e1-build", str(build), "--e2-junit", str(e2f), "--json", str(tmp_path / "o.json"),
            "--markdown", str(tmp_path / "o.md"), "--inventory-markdown", str(tmp_path / "inv.md")]
    if e2env:
        (tmp_path / "env.json").write_text(json.dumps({"run_id": "r1", "checks": {"network": {"ok": True}}}))
        args += ["--e2-environment", str(tmp_path / "env.json"), "--run-id", "r1"]
    if stamp:
        (tmp_path / "stamp.json").write_text(json.dumps(stamp if isinstance(stamp, dict) else stamp_doc()))
        args += ["--build-stamp", str(tmp_path / "stamp.json")]
    for name, doc in (("image", image), ("config", config)):
        if doc is not None:
            (tmp_path / f"{name}.json").write_text(doc if isinstance(doc, str) else json.dumps(doc))
            args += ["--image-identity" if name == "image" else "--configuration-identity", str(tmp_path / f"{name}.json")]
    return args


CI_ENV = ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_EVENT_NAME", "PR_HEAD_SHA", "E2_RUN_ID")


def run(tmp_path, monkeypatch, extra=(), **kw):
    for k in CI_ENV:
        monkeypatch.delenv(k, raising=False)
    rc = R.main(make_inputs(tmp_path, **kw) + list(extra))
    return rc, json.loads((tmp_path / "o.json").read_text())


def has(o, fragment):
    return any(fragment in p for p in o["problems"])


# ------------------------------------------------------------------------------- baseline
def test_matrix_parsing():
    m = R.parse_matrix(matrix_text(ROWS))
    assert list(m) == ["SVO-SIM-001", "SVO-SIM-005", "SVO-DEP-007", "SVO-PER-001"]
    assert m["SVO-PER-001"]["environments"] == ["E2", "E5"] and m["SVO-DEP-007"]["requirement"] == "V2-DEP-007"
    with pytest.raises(ValueError):
        R.parse_matrix("no matrix")
    with pytest.raises(ValueError):
        R.parse_matrix(matrix_text(ROWS + [("V2-SIM-001", "E1")]))


def test_real_map_matches_the_real_matrix():
    m = R.parse_matrix((REPO / R.DESIGN).read_text(encoding="utf-8"))
    emap = yaml.safe_load((REPO / R.MAP).read_text(encoding="utf-8"))
    assert emap["format"] == R.MAP_FORMAT
    assert len(m) == emap["matrix"]["rows"] == 228
    for c in emap["claims"]:
        assert c["svo"] in m, c["svo"]
        assert c["scope"] in ("complete", "partial", "outstanding")
        assert R._claim_problems(c["svo"], c, m[c["svo"]]["environments"]) == [], c["svo"]
        for key in ("statement", "outstanding"):  # an unquoted " #" would silently cut a text short
            assert not c.get(key) or c[key].rstrip().endswith((".", ")")), (c["svo"], key, c[key])
        for t in c["tests"]:
            assert t["tier"] in ("E1", "E2")
            if t["tier"] == "E1":   # every E1 selector says how its configuration identity is accounted for
                cfg = str(t.get("configuration"))
                assert cfg == "recorded" or cfg.startswith(R.NOT_APPLICABLE), (c["svo"], t)


def test_real_map_follows_the_icp_increment_allocation():
    """Profiles and device rules INC-6, records and time INC-7. INC-4 (supervisor) and INC-5 (battery, faults, qualification record) are
    delivered: no claim waits for them any more, and the claims that did now name their evidence."""
    emap = yaml.safe_load((REPO / R.MAP).read_text(encoding="utf-8"))
    text = {c["svo"]: c.get("outstanding", "") for c in emap["claims"]}
    assert not [svo for svo, t in text.items() if "INC-4" in t or "INC-5" in t]
    cfg004 = next(c for c in emap["claims"] if c["svo"] == "SVO-CFG-004")
    assert 88 in cfg004["issues"] and any("test_a_divergent_host_and_a_late_one" in t.get("cases", []) for t in cfg004["tests"])
    saf006 = next(c for c in emap["claims"] if c["svo"] == "SVO-SAF-006")
    assert {44, 91} <= set(saf006["issues"]) and any(t["module"] == "e2.test_e2_battery_chain" for t in saf006["tests"])
    assert "provider" in text["SVO-SAF-006"], "C6 satisfied by a real record stays outstanding"
    assert "INC-6" in text["SVO-SIM-003"] and "INC-6" in text["SVO-DEP-003"]
    assert "INC-7" in text["SVO-SIM-006"] and "INC-7" in text["SVO-DEP-004"]


def test_dispositions_and_full_inventory(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch)
    assert rc == 0 and o["result"] == "PASS", o["problems"]
    inv = o["inventory"]
    assert sorted(inv) == sorted(R.parse_matrix(matrix_text(ROWS)))
    assert sum(len(v) for v in o["dispositions"].values()) == len(ROWS)
    assert inv["SVO-SIM-005"]["disposition"] == "PASS"
    assert inv["SVO-DEP-007"]["disposition"] == "PARTIAL"
    assert [e["test"] for e in inv["SVO-DEP-007"]["evidence"]["E2"]] == ["e2.test_b::test_flag_modified"]
    assert inv["SVO-DEP-007"]["supporting"]["E1"][0]["test"] == "pkg.test.test_a::test_one"
    assert inv["SVO-PER-001"]["disposition"] == "UNVERIFIED" and inv["SVO-SIM-001"]["disposition"] == "UNVERIFIED"
    assert o["totals"]["E1"]["passed"] == 3 and o["totals"]["E2"]["passed"] == 2   # tiers never mixed
    assert inv["SVO-SIM-005"]["evidence"]["E2"][0]["configuration_identity"] == SHA_A
    assert inv["SVO-SIM-005"]["evidence"]["E1"][0]["configuration_identity"] == NA
    assert "SVO-SIM-001" in (tmp_path / "inv.md").read_text() and "SVO-SIM-001" not in (tmp_path / "o.md").read_text()


def test_package_totals_are_reported_separately_from_objective_counts(tmp_path, monkeypatch):
    """Regression (SIM-005 count): a package total is not the number of tests used for an objective."""
    e1 = E1_DEFAULT + [("pkg.test.test_other", "test_x", "passed", {})]
    rc, o = run(tmp_path, monkeypatch, e1=e1)
    assert rc == 0, o["problems"]
    assert o["package_totals"]["E1"]["pkg"]["passed"] == 4                       # every result of the package
    assert len(o["inventory"]["SVO-SIM-005"]["evidence"]["E1"]) == 3             # distinct evidence of the objective
    md = (tmp_path / "o.md").read_text()
    assert "Package totals" in md and "| 3/3 | 2/2 |" in md


def test_failure_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[E2("test_flag_modified", "failed"), E2("test_other")])
    assert rc == 1 and o["inventory"]["SVO-DEP-007"]["disposition"] == "FAIL"
    assert o["inventory"]["SVO-SIM-005"]["disposition"] == "FAIL"


def test_error_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e1=[("pkg.test.test_a", "test_one", "error", {})] + E1_DEFAULT[1:])
    assert rc == 1 and has(o, "error")


def test_skip_fails_and_is_inconclusive(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[E2("test_flag_modified", "skipped"), E2("test_other")])
    assert rc == 1 and o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE" and has(o, "skipped")


def test_missing_test_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[E2("test_other")])
    assert rc == 1 and has(o, "missing test") and has(o, "test_flag*")
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"


def test_missing_e2_results_fail(tmp_path, monkeypatch):
    args = make_inputs(tmp_path)
    (tmp_path / "e2out" / "junit-e2.xml").unlink()
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1
    assert any("E2 stage produced no results" in p for p in json.loads((tmp_path / "o.json").read_text())["problems"])


def test_malformed_junit_fails(tmp_path, monkeypatch):
    args = make_inputs(tmp_path)
    (tmp_path / "build" / "pkg" / "pytest.xml").write_text("<testsuites><testcase")
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1


def test_stale_results_fail(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, extra=["--not-before", "2027-01-11T00:00:00"])
    assert rc == 1 and sum("stale" in p for p in o["problems"]) == 2


def test_unknown_svo_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, claims=[{"svo": "SVO-XYZ-001", "scope": "partial", "tests": []}])
    assert rc == 1 and has(o, "not a §32.4")


def test_matrix_drift_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, matrix_rows=228)
    assert rc == 1 and has(o, "written against 228")


def test_map_of_the_previous_format_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, map_format="billiebot.svo_evidence_map/1")
    assert rc == 1 and has(o, "evidence map format")


def test_environment_not_named_by_the_matrix_fails_unless_supporting(tmp_path, monkeypatch):
    claims = [{"svo": "SVO-DEP-007", "scope": "complete", "required_environments": ["E1"],
               "tests": [{"tier": "E1", "module": "pkg.test.test_a", "configuration": NA}]}]
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and has(o, "matrix names ['E2']")
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"


def test_e1_result_labelled_e2_is_refused(tmp_path, monkeypatch):
    e1 = [("pkg.test.test_a", "test_one", "passed", {"environment": "E2"})] + E1_DEFAULT[1:]
    rc, o = run(tmp_path, monkeypatch, e1=e1)
    assert rc == 1 and has(o, "is labelled E2")
    assert o["inventory"]["SVO-SIM-005"]["disposition"] == "INCONCLUSIVE"


def test_e2_environment_record_of_another_run_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, extra=["--run-id", "r2"])
    assert rc == 1 and has(o, "not 'r2'") and has(o, "belongs to run 'r1', not 'r2'")


def test_failed_e2_environment_checks_fail(tmp_path, monkeypatch):
    args = make_inputs(tmp_path)
    (tmp_path / "env.json").write_text(json.dumps({"run_id": "r1", "checks": {"network": {"ok": False}}}))
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1


def test_missing_build_identity_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, stamp=False)
    assert rc == 1 and has(o, "build stamp")


def test_commit_under_test_must_be_the_built_commit(tmp_path, monkeypatch):
    args = make_inputs(tmp_path) + ["--require-build-commit"]
    monkeypatch.setenv("GITHUB_SHA", "d" * 40)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("PR_HEAD_SHA", "e" * 40)
    assert R.main(args) == 1
    o = json.loads((tmp_path / "o.json").read_text())
    assert o["pull_request_head"] == "e" * 40 and o["commit_meaning"].startswith("pull-request merge commit")
    assert has(o, "differs from the commit under test")


# ----------------------------------------------- INC2-F01: each required case on its own
def test_one_matching_case_does_not_hide_another_missing_case(tmp_path, monkeypatch):
    """Regression: the original matched all cases of a selector together; one match hid a missing case."""
    claims = claims_default()
    claims[1]["tests"][0]["cases"] = ["test_flag*", "test_absent"]
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and has(o, "e2.test_b::test_absent")
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"


def test_overlapping_selectors_count_a_test_once(tmp_path, monkeypatch):
    claims = claims_default()
    claims[1]["tests"][0]["cases"] = ["test_flag*", "test_flag_modified", "test_*"]
    claims[1]["tests"].append({"tier": "E2", "module": "e2.test_b", "cases": ["test_other"]})
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 0, o["problems"]
    assert sorted(e["test"] for e in o["inventory"]["SVO-DEP-007"]["evidence"]["E2"]) == [
        "e2.test_b::test_flag_modified", "e2.test_b::test_other"]


def test_a_counted_test_is_not_also_reported_as_supporting(tmp_path, monkeypatch):
    claims = claims_default()
    claims[0]["tests"].append({"tier": "E1", "module": "pkg.test.test_a", "cases": ["test_one"], "supporting": True,
                               "configuration": NA})
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 0 and "E1" not in o["inventory"]["SVO-SIM-005"]["supporting"]


def test_parametrized_case_listed_explicitly_must_exist(tmp_path, monkeypatch):
    claims = claims_default()
    claims[0]["tests"][0]["cases"] = ["test_two[1]", "test_two[2]", "test_two[3]"]
    rc, o = run(tmp_path / "missing", monkeypatch, claims=claims)
    assert rc == 1 and has(o, "test_two[3]") and not has(o, "test_two[1] result")
    claims[0]["tests"][0]["cases"] = ["test_two[1]", "test_two[2]"]
    rc, o = run(tmp_path / "ok", monkeypatch, claims=claims)
    assert rc == 0 and len(o["inventory"]["SVO-SIM-005"]["evidence"]["E1"]) == 2


def test_explicit_parametrization_is_exact_and_a_base_name_selects_all():
    cases = [{"classname": "m", "name": n} for n in ("t[1]", "t[11]", "t_x")]
    assert [c["name"] for c in R._select(cases, "m", "t[1]")] == ["t[1]"]
    assert [c["name"] for c in R._select(cases, "m", "t")] == ["t[1]", "t[11]"]
    assert R._select(cases, "other", "t") == []


# --------------------------------------------------- INC2-F01: required environments
def test_claim_requiring_e1_and_e2_cannot_pass_on_e1_alone(tmp_path, monkeypatch):
    """Regression: the original passed a complete E1+E2 claim with no E2 evidence at all."""
    claims = claims_default()
    claims[0]["tests"] = [claims[0]["tests"][0]]                      # E1 only
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and has(o, "required environment E2 has no valid passing evidence")
    assert o["inventory"]["SVO-SIM-005"]["disposition"] == "INCONCLUSIVE"


def test_complete_claim_must_require_every_matrix_tier(tmp_path, monkeypatch):
    claims = claims_default()
    claims[0]["required_environments"] = ["E1"]
    claims[0]["tests"][1]["supporting"] = True
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and has(o, "are not required") and o["inventory"]["SVO-SIM-005"]["disposition"] == "INCONCLUSIVE"


def test_complete_claim_must_account_for_physical_environments(tmp_path, monkeypatch):
    claims = [{"svo": "SVO-PER-001", "scope": "complete", "required_environments": ["E2"], "outstanding_environments": [],
               "tests": [{"tier": "E2", "module": "e2.test_b"}]}]
    rc, o = run(tmp_path / "unaccounted", monkeypatch, claims=claims)
    assert rc == 1 and has(o, "['E5'] are neither required nor declared outstanding")
    claims[0]["outstanding_environments"] = ["E5"]
    rc, o = run(tmp_path / "ok", monkeypatch, claims=claims)
    assert rc == 0 and o["inventory"]["SVO-PER-001"]["disposition"] == "PASS"    # E5 is never required mechanically


@pytest.mark.parametrize("change, fragment", [
    (lambda c: c.update(required_environments=["E5"]), "cannot produce"),
    (lambda c: c.update(outstanding_environments=["E2"]), "both required and outstanding"),
    (lambda c: c.update(required_environments=[]), "names no required environment"),
    (lambda c: c.update(required_environments="E2"), "must be lists"),
    (lambda c: c["tests"].append({"tier": "E1", "module": "pkg.test.test_a", "configuration": NA}), "is not a required"),
])
def test_inconsistent_environment_declarations_fail(tmp_path, monkeypatch, change, fragment):
    claims = claims_default()
    change(claims[1])
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and has(o, fragment), o["problems"]
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"


def test_only_supporting_evidence_in_a_required_environment_is_not_evidence(tmp_path, monkeypatch):
    claims = claims_default()
    claims[1]["tests"][0]["supporting"] = True
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and has(o, "SVO-DEP-007: required environment E2 has no valid passing evidence")


# ------------------------------------------- INC2-F01: evidence identity and raw evidence
@pytest.mark.parametrize("kw, fragment", [
    ({"configuration_identity": ""}, "lacks evidence identity"),
    ({"data_source": "PHYSICAL"}, "data source PHYSICAL"),
    ({"environment": "E1"}, "labelled E1"),
    ({"configuration_identity": "abc"}, "neither a SHA-256"),
    ({"configuration_identity": "NOT_APPLICABLE: "}, "NOT_APPLICABLE without a reason"),
    ({"configuration_identity": f"h={SHA_A};h={SHA_B}"}, "named twice"),
    ({"run_id": "r0"}, "belongs to run 'r0'"),
    ({"scenario_id": "s1"}, "scenario identity incomplete"),
    ({"scenario_id": "s1;s2", "scenario_sha256": SHA_S}, "scenario identity malformed"),
    ({"scenario_id": "s1", "scenario_sha256": "xyz"}, "scenario identity malformed"),
])
def test_e2_identity_must_be_well_formed(tmp_path, monkeypatch, kw, fragment):
    rc, o = run(tmp_path, monkeypatch, e2=[E2("test_flag_modified", **kw), E2("test_other")])
    assert rc == 1 and has(o, fragment), o["problems"]
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"


@pytest.mark.parametrize("key", R.E2_REQUIRED)
def test_e2_result_without_an_identity_element_is_refused(tmp_path, monkeypatch, key):
    c = E2("test_flag_modified")
    del c["case"][3][key]
    rc, o = run(tmp_path, monkeypatch, e2=[c, E2("test_other")])
    assert rc == 1 and has(o, f"lacks evidence identity ['{key}']")


def test_e2_raw_evidence_must_exist_in_this_run(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[E2("test_flag_modified", raw=False), E2("test_other")])
    assert rc == 1 and has(o, "does not exist in this run's evidence")


@pytest.mark.parametrize("ref", ["/etc", "../outside", "runs/../../outside"])
def test_e2_raw_reference_cannot_leave_the_evidence_directory(tmp_path, monkeypatch, ref):
    (tmp_path / "outside").mkdir()
    rc, o = run(tmp_path, monkeypatch, e2=[E2("test_flag_modified", raw=False, raw_ref=ref), E2("test_other")])
    assert rc == 1 and has(o, "not a path inside the E2 output directory")


def test_e2_raw_reference_cannot_escape_through_a_symlink(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    c = E2("test_flag_modified", raw=False, raw_ref="runs/link")
    (outside / "evidence.json").write_text(json.dumps(c["case"][3], sort_keys=True))
    args = make_inputs(tmp_path, e2=[c, E2("test_other")])
    (tmp_path / "e2out" / "runs" / "link").symlink_to(outside)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1
    assert any("escapes the E2 output directory" in p for p in json.loads((tmp_path / "o.json").read_text())["problems"])


def test_e2_properties_must_equal_the_raw_evidence(tmp_path, monkeypatch):
    args = make_inputs(tmp_path)
    ev = tmp_path / "e2out" / "runs" / "test_flag_modified" / "evidence.json"
    ev.write_text(json.dumps({**json.loads(ev.read_text()), "data_source": "SIMULATED"}))
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1
    assert any("differ from the raw evidence.json in ['data_source']" in p
               for p in json.loads((tmp_path / "o.json").read_text())["problems"])


def _scenario(sid="s1", sha=SHA_S, ds="MOCK"):
    return {"scenario_id": sid, "scenario_sha256": sha, "data_source": ds, "seed": 1, "synthetic": True}


def test_scenario_identity_is_checked_against_the_simulator_record(tmp_path, monkeypatch):
    ok = E2("test_flag_modified", scenario=_scenario(), scenario_id="s1", scenario_sha256=SHA_S)
    rc, o = run(tmp_path / "ok", monkeypatch, e2=[ok, E2("test_other")])
    assert rc == 0, o["problems"]
    bad = E2("test_flag_modified", scenario=_scenario(sha=SHA_B), scenario_id="s1", scenario_sha256=SHA_S)
    rc, o = run(tmp_path / "bad", monkeypatch, e2=[bad, E2("test_other")])
    assert rc == 1 and has(o, "was not recorded by a simulator of this run")
    other = E2("test_flag_modified", scenario=_scenario(ds="SIMULATED"), scenario_id="s1", scenario_sha256=SHA_S)
    rc, o = run(tmp_path / "ds", monkeypatch, e2=[other, E2("test_other")])
    assert rc == 1 and has(o, "a simulator recorded data source 'SIMULATED'")


def test_configuration_identity_is_checked_against_the_runtime_identity_artifacts(tmp_path, monkeypatch):
    ok = E2("test_flag_modified", identities=[("h1", SHA_A, "MOCK")])
    rc, o = run(tmp_path / "ok", monkeypatch, e2=[ok, E2("test_other")])
    assert rc == 0, o["problems"]
    for sub, c, fragment in [
        ("cfg", E2("test_flag_modified", identities=[("h1", SHA_B, "MOCK")]), "another configuration identity"),
        ("ds", E2("test_flag_modified", identities=[("h1", SHA_A, "REPLAY")]), "has data source 'REPLAY'"),
        ("na", E2("test_flag_modified", identities=[("h1", SHA_A, "MOCK")], configuration_identity="NOT_APPLICABLE: x"),
         "its configuration identity is NOT_APPLICABLE"),
    ]:
        rc, o = run(tmp_path / sub, monkeypatch, e2=[c, E2("test_other")])
        assert rc == 1 and has(o, fragment), (sub, o["problems"])


def test_multi_host_identity_keeps_the_host_association(tmp_path, monkeypatch):
    two = [("e2-jetson", SHA_A, "MOCK"), ("e2-pi", SHA_B, "MOCK")]
    ok = E2("test_flag_modified", identities=two, configuration_identity=f"e2-jetson={SHA_A};e2-pi={SHA_B}")
    rc, o = run(tmp_path / "ok", monkeypatch, e2=[ok, E2("test_other")])
    assert rc == 0, o["problems"]
    swapped = E2("test_flag_modified", identities=two, configuration_identity=f"e2-jetson={SHA_B};e2-pi={SHA_A}")
    rc, o = run(tmp_path / "swap", monkeypatch, e2=[swapped, E2("test_other")])
    assert rc == 1 and has(o, "configuration identity of host e2-jetson differs")


def test_invalid_identity_of_an_unclaimed_e2_result_still_fails_the_run(tmp_path, monkeypatch):
    claims = claims_default()[1:]
    claims[0]["tests"][0]["cases"] = ["test_flag_modified"]
    rc, o = run(tmp_path, monkeypatch, claims=claims, e2=[E2("test_flag_modified"), E2("test_other", run_id="r0")])
    assert rc == 1 and has(o, "test_other belongs to run 'r0'")
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "PARTIAL"


# ------------------------------------------------- INC2-F01: E1 configuration identity
def test_e1_recorded_configuration_identity_is_used(tmp_path, monkeypatch):
    e1 = [("pkg.test.test_a", "test_one", "passed", {"configuration_identity": SHA_A})] + E1_DEFAULT[1:]
    claims = claims_default()
    claims[0]["tests"][0].update(cases=["test_one"], configuration="recorded")
    rc, o = run(tmp_path, monkeypatch, e1=e1, claims=claims)
    assert rc == 0 and o["inventory"]["SVO-SIM-005"]["evidence"]["E1"][0]["configuration_identity"] == SHA_A


def test_e1_test_without_configuration_identity_or_declared_reason_is_invalid(tmp_path, monkeypatch):
    claims = claims_default()
    del claims[0]["tests"][0]["configuration"]
    rc, o = run(tmp_path / "undeclared", monkeypatch, claims=claims)
    assert rc == 1 and has(o, "declares no NOT_APPLICABLE reason")
    assert o["inventory"]["SVO-SIM-005"]["disposition"] == "INCONCLUSIVE"
    claims[0]["tests"][0]["configuration"] = "recorded"
    rc, o = run(tmp_path / "recorded", monkeypatch, claims=claims)
    assert rc == 1 and has(o, "records no configuration identity although its selector requires one")


def test_e1_malformed_configuration_identity_is_invalid(tmp_path, monkeypatch):
    e1 = [("pkg.test.test_a", "test_one", "passed", {"configuration_identity": "12ab"})] + E1_DEFAULT[1:]
    rc, o = run(tmp_path, monkeypatch, e1=e1)
    assert rc == 1 and has(o, "neither a SHA-256") and o["inventory"]["SVO-SIM-005"]["disposition"] == "INCONCLUSIVE"


def test_configuration_identity_values():
    assert R.configuration_identity_problem(SHA_A) is None
    assert R.configuration_identity_problem("NOT_APPLICABLE: no configuration") is None
    assert R.configuration_identity_problem(f"jetson={SHA_A};pi={SHA_B}") is None
    assert R.configuration_identity_problem(f"jetson#1={SHA_A};jetson#2={SHA_B}") is None
    for bad in ("", None, "A" * 64, "a" * 63, f"jetson={SHA_A}", f"jetson={SHA_A};pi=xyz", "NOT_APPLICABLE:x"):
        assert R.configuration_identity_problem(bad), bad


# ------------------------------------------------------------- INC2-F01: CI identity
@pytest.mark.parametrize("change, fragment", [
    (lambda s: s.update(format="x"), "unknown format"),
    (lambda s: s["repository_commit"].update(value="zz"), "40-hex"),
    (lambda s: s["repository_commit"].update(status="NOT_ESTABLISHED"), "40-hex"),
    (lambda s: s["source_tree_state"].update(value="dirty"), "clean or modified"),
    (lambda s: s.pop("repository_tag"), "tag missing"),
])
def test_malformed_build_stamp_fails(tmp_path, monkeypatch, change, fragment):
    st = stamp_doc()
    change(st)
    rc, o = run(tmp_path, monkeypatch, stamp=st)
    assert rc == 1 and has(o, fragment) and o["build_identity"] is None


def test_ci_identity_is_mandatory_when_required(tmp_path, monkeypatch):
    rc, o = run(tmp_path / "ok", monkeypatch, extra=["--require-ci-identity"], image=IMAGE, config=CONFIG)
    assert rc == 0, o["problems"]
    assert o["repository_configuration"]["configuration_sha256"] == SHA_A
    rc, o = run(tmp_path / "missing", monkeypatch, extra=["--require-ci-identity"])
    assert rc == 1 and has(o, "image identity missing") and has(o, "repository configuration identity missing")
    rc, o = run(tmp_path / "local", monkeypatch)                       # locally (no flag) absence is reported only
    assert rc == 0 and o["image"] is None


@pytest.mark.parametrize("image, config, fragment", [
    ({"image": {"id": "sha256:xyz", "architecture": "amd64"}}, CONFIG, "not a sha256 image id"),
    ({"image": {"id": "sha256:" + "1" * 64}}, CONFIG, "architecture missing"),
    ("{not json", CONFIG, "image identity missing or malformed"),
    (IMAGE, {**CONFIG, "configuration_sha256": "abc"}, "configuration_sha256 is not a SHA-256"),
    (IMAGE, {k: v for k, v in CONFIG.items() if k != "status"}, "shared or status section malformed"),
    (IMAGE, "[]", "repository configuration identity missing or malformed"),
])
def test_malformed_ci_identity_fails(tmp_path, monkeypatch, image, config, fragment):
    rc, o = run(tmp_path, monkeypatch, extra=["--require-ci-identity"], image=image, config=config)
    assert rc == 1 and has(o, fragment)


# ------------------------------------------------------------------ exit status
def test_problems_set_the_exit_status_of_the_command_line(tmp_path):
    """The workflow relies on the exit status; every problem is fatal."""
    args = make_inputs(tmp_path, e2=[E2("test_other")])
    env = {k: v for k, v in os.environ.items() if k not in CI_ENV}
    p = subprocess.run([sys.executable, str(Path(R.__file__)), *args], capture_output=True, text=True, env=env)
    assert p.returncode == 1 and "Result: FAIL" in p.stdout
    ok = make_inputs(tmp_path / "ok")
    assert subprocess.run([sys.executable, str(Path(R.__file__)), *ok], capture_output=True, env=env).returncode == 0


# ------------------------------- INC2B-F01: runtime identity artifacts cannot disappear unnoticed
ONE = [("e2-host-a", SHA_A, "MOCK")]
TWO = [("e2-jetson", SHA_A, "MOCK"), ("e2-pi", SHA_B, "MOCK")]
TWO_CFG = f"e2-jetson={SHA_A};e2-pi={SHA_B}"


def _rejected(tmp_path, monkeypatch, case, fragment):
    rc, o = run(tmp_path, monkeypatch, e2=[case, E2("test_other")])
    assert rc == 1 and has(o, fragment), o["problems"]
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"          # never PASS on invalid evidence
    assert o["inventory"]["SVO-SIM-005"]["disposition"] == "INCONCLUSIVE"
    return o


def _accepted(tmp_path, monkeypatch, case):
    rc, o = run(tmp_path, monkeypatch, e2=[case, E2("test_other")])
    assert rc == 0, o["problems"]
    assert o["inventory"]["SVO-DEP-007"]["disposition"] == "PARTIAL"
    return o


def test_valid_single_host_evidence_and_matching_artifact_is_accepted(tmp_path, monkeypatch):
    _accepted(tmp_path, monkeypatch, E2("test_flag_modified", identities=ONE))


def test_valid_multi_host_evidence_and_matching_artifacts_are_accepted(tmp_path, monkeypatch):
    _accepted(tmp_path, monkeypatch, E2("test_flag_modified", identities=TWO, configuration_identity=TWO_CFG))


def test_all_required_artifacts_removed_with_other_evidence_retained_is_rejected(tmp_path, monkeypatch):
    """Regression of the principal false positive: JUnit result, evidence.json and run directory kept,
    every runtime identity artifact gone. 766ee7c skipped the comparison when no artifact was found."""
    _rejected(tmp_path / "one", monkeypatch, E2("test_flag_modified", identities=ONE, write=()),
              "runtime identity artifact of host e2-host-a (e2-host-a-identity.json) is missing")
    _rejected(tmp_path / "two", monkeypatch, E2("test_flag_modified", identities=TWO, write=(), configuration_identity=TWO_CFG),
              "runtime identity artifact of host e2-pi (e2-pi-identity.json) is missing")


def test_one_required_multi_host_artifact_removed_is_rejected(tmp_path, monkeypatch):
    o = _rejected(tmp_path, monkeypatch, E2("test_flag_modified", identities=TWO, write=("e2-jetson",),
                                            configuration_identity=TWO_CFG), "host e2-pi (e2-pi-identity.json) is missing")
    assert not has(o, "e2-jetson (e2-jetson-identity.json) is missing")


def test_unexpected_host_artifact_is_rejected(tmp_path, monkeypatch):
    extra = [("e2-intruder-identity.json", identity_doc("e2-intruder"))]
    _rejected(tmp_path / "declared", monkeypatch, E2("test_flag_modified", identities=ONE, extra_artifacts=extra),
              "unexpected runtime identity artifact e2-intruder-identity.json (host 'e2-intruder')")
    _rejected(tmp_path / "nested", monkeypatch,
              E2("test_flag_modified", extra_artifacts=[("deep/er/x.json", identity_doc("e2-x"))]),
              "unexpected runtime identity artifact deep/er/x.json")


def test_ambiguous_duplicate_host_is_rejected(tmp_path, monkeypatch):
    extra = [("copy/e2-host-a.json", identity_doc("e2-host-a"))]
    _rejected(tmp_path, monkeypatch, E2("test_flag_modified", identities=ONE, extra_artifacts=extra),
              "host 'e2-host-a' has more than one artifact")


def test_host_configuration_identity_disagreeing_with_the_declaration_is_rejected(tmp_path, monkeypatch):
    _rejected(tmp_path / "one", monkeypatch, E2("test_flag_modified", identities=[("e2-host-a", SHA_B, "MOCK")]),
              "reports another configuration identity")
    _rejected(tmp_path / "two", monkeypatch,
              E2("test_flag_modified", identities=TWO, configuration_identity=f"e2-jetson={SHA_A};e2-pi={SHA_A}"),
              "configuration identity of host e2-pi differs")
    _rejected(tmp_path / "hosts", monkeypatch,
              E2("test_flag_modified", identities=TWO, configuration_identity=f"e2-jetson={SHA_A};e2-other={SHA_B}"),
              "the observed hosts are ['e2-jetson', 'e2-pi']")
    _rejected(tmp_path / "bare", monkeypatch, E2("test_flag_modified", identities=TWO),
              "several hosts observed: the configuration identity must name each host")


@pytest.mark.parametrize("content, fragment", [
    ("{not json", "is unreadable or malformed"),
    (json.dumps({"host": "e2-host-a"}), "is unreadable or malformed"),
    (json.dumps(identity_doc("e2-other")), "names host 'e2-other', declared e2-host-a"),
    (json.dumps({**identity_doc("e2-host-a"), "elements": {}}), "establishes no configuration identity"),
    (json.dumps({**identity_doc("e2-host-a"), "elements": {"configuration_identity": {"status": "NOT_ESTABLISHED",
                                                                                       "value": ""}}}),
     "establishes no configuration identity"),
    (json.dumps(identity_doc("e2-host-a", ds="PHYSICAL")), "has data source 'PHYSICAL'"),
])
def test_unreadable_or_malformed_required_artifact_is_rejected(tmp_path, monkeypatch, content, fragment):
    c = E2("test_flag_modified", identities=ONE, write=(), extra_artifacts=[("e2-host-a-identity.json", content)])
    _rejected(tmp_path, monkeypatch, c, fragment)


def test_legitimate_negative_publication_test_without_artifact_is_accepted(tmp_path, monkeypatch):
    c = E2("test_flag_modified", runtime_identity_artifacts="NONE: negative publication, PHYSICAL refused")
    o = _accepted(tmp_path, monkeypatch, c)
    assert o["inventory"]["SVO-DEP-007"]["evidence"]["E2"][0]["invalid"] == []


def test_negative_publication_test_with_a_valid_control_publisher_is_accepted(tmp_path, monkeypatch):
    """The refused subjects leave no artifact; only the control's is declared and required."""
    _accepted(tmp_path, monkeypatch, E2("test_flag_modified", identities=[("e2-control", SHA_A, "MOCK")]))


def test_negative_publication_test_that_published_is_rejected(tmp_path, monkeypatch):
    c = E2("test_flag_modified", runtime_identity_artifacts="NONE: negative publication",
           extra_artifacts=[("e2-physical.json", identity_doc("e2-physical"))])
    _rejected(tmp_path, monkeypatch, c, "unexpected runtime identity artifact e2-physical.json")


@pytest.mark.parametrize("value, fragment", [
    ("NONE: ", "no reason given"),
    ("NOT_APPLICABLE:", "no reason given"),
    ("e2-host-a", "is not host=relative-path pairs"),
    ("e2-host-a=/abs/x.json", "is not host=relative-path pairs"),
    ("e2-host-a=../x.json", "is not host=relative-path pairs"),
    ("e2-host-a=a.json;e2-host-a=b.json", "names host e2-host-a twice"),
])
def test_malformed_runtime_identity_declaration_is_rejected(tmp_path, monkeypatch, value, fragment):
    _rejected(tmp_path, monkeypatch, E2("test_flag_modified", runtime_identity_artifacts=value), fragment)


def test_declared_artifact_cannot_be_a_symlink_out_of_the_run_directory(tmp_path, monkeypatch):
    outside = tmp_path / "outside.json"
    tmp_path.mkdir(parents=True, exist_ok=True)
    outside.write_text(json.dumps(identity_doc("e2-host-a")))
    args = make_inputs(tmp_path, e2=[E2("test_flag_modified", identities=ONE, write=()), E2("test_other")])
    (tmp_path / "e2out/runs/test_flag_modified/e2-host-a-identity.json").symlink_to(outside)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1
    o = json.loads((tmp_path / "o.json").read_text())
    assert has(o, "is not a file of this run directory")
