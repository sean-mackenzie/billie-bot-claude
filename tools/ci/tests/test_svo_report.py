"""Tests of the per-SVO evidence report (tools/ci/svo_report.py). Synthetic JUnit, matrix and map
fixtures only; one test also checks the real map against the real §32.4 matrix."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import svo_report as R  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
HEAD = "| Requirement | Verification objective | M | Env. | Prerequisites | Proposed acceptance criterion | Existing evidence | Status | Outstanding evidence |"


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


E2P = {"environment": "E2", "data_source": "MOCK", "configuration_identity": "abc", "raw_ref": "runs/x"}


def setup(tmp_path, *, e1=None, e2=None, claims=None, rows=ROWS, matrix_rows=None, e2env=True, stamp=True):
    repo = tmp_path / "repo"
    (repo / "docs/design").mkdir(parents=True)
    (repo / R.DESIGN).write_text(matrix_text(rows))
    (repo / "tools/ci").mkdir(parents=True)
    claims = claims if claims is not None else [
        {"svo": "SVO-SIM-005", "issues": [102], "scope": "complete", "statement": "s",
         "tests": [{"tier": "E1", "module": "pkg.test.test_a"}, {"tier": "E2", "module": "e2.test_b"}]},
        {"svo": "SVO-DEP-007", "issues": [98], "scope": "partial", "statement": "s",
         "tests": [{"tier": "E2", "module": "e2.test_b", "cases": ["test_flag*"]},
                   {"tier": "E1", "module": "pkg.test.test_a", "cases": ["test_one"], "supporting": True}]},
        {"svo": "SVO-PER-001", "issues": [98], "scope": "outstanding", "statement": "s", "outstanding": "INC-8",
         "tests": [{"tier": "E1", "module": "pkg.test.test_a", "cases": ["test_one"]}]},
    ]
    (repo / R.MAP).write_text(yaml.safe_dump({"format": "x", "matrix": {"rows": matrix_rows or len(rows)}, "claims": claims}))
    build = tmp_path / "build"
    (build / "pkg").mkdir(parents=True)
    junit(build / "pkg" / "pytest.xml", e1 if e1 is not None else
          [("pkg.test.test_a", "test_one", "passed", {}), ("pkg.test.test_a", "test_two[1]", "passed", {})])
    e2f = junit(tmp_path / "junit-e2.xml", e2 if e2 is not None else
                [("e2.test_b", "test_flag_modified", "passed", E2P), ("e2.test_b", "test_other", "passed", E2P)])
    args = ["--repo", str(repo), "--e1-build", str(build), "--e2-junit", str(e2f), "--json", str(tmp_path / "o.json"),
            "--markdown", str(tmp_path / "o.md"), "--inventory-markdown", str(tmp_path / "inv.md")]
    if e2env:
        (tmp_path / "env.json").write_text(json.dumps({"run_id": "r1", "checks": {"network": {"ok": True}}}))
        args += ["--e2-environment", str(tmp_path / "env.json"), "--run-id", "r1"]
    if stamp:
        (tmp_path / "stamp.json").write_text(json.dumps({k: {"status": "ESTABLISHED", "value": "c" * 40, "detail": ""} for k in
                                                         ("repository_commit", "repository_tag", "source_tree_state")}
                                                        | {"stamped_at": "t", "detached": True, "shallow": True}))
        args += ["--build-stamp", str(tmp_path / "stamp.json")]
    return args


def run(tmp_path, monkeypatch, extra=(), **kw):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    rc = R.main(setup(tmp_path, **kw) + list(extra))
    return rc, json.loads((tmp_path / "o.json").read_text())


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
    assert len(m) == emap["matrix"]["rows"] == 228
    for c in emap["claims"]:
        assert c["svo"] in m, c["svo"]
        assert c["scope"] in ("complete", "partial", "outstanding")
        for key in ("statement", "outstanding"):  # an unquoted " #" would silently cut a text short
            assert not c.get(key) or c[key].rstrip().endswith((".", ")")), (c["svo"], key, c[key])
        for t in c["tests"]:
            assert t["tier"] in ("E1", "E2")
            assert t.get("supporting") or c["scope"] == "outstanding" or t["tier"] in m[c["svo"]]["environments"], (c["svo"], t)


def test_dispositions_and_full_inventory(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch)
    assert rc == 0 and o["result"] == "PASS", o["problems"]
    inv = o["inventory"]
    assert len(inv) == 4
    assert inv["SVO-SIM-005"]["disposition"] == "PASS"
    assert inv["SVO-DEP-007"]["disposition"] == "PARTIAL"
    assert [e["test"] for e in inv["SVO-DEP-007"]["evidence"]["E2"]] == ["e2.test_b::test_flag_modified"]
    assert inv["SVO-DEP-007"]["supporting"]["E1"][0]["test"] == "pkg.test.test_a::test_one"
    assert inv["SVO-PER-001"]["disposition"] == "UNVERIFIED" and inv["SVO-SIM-001"]["disposition"] == "UNVERIFIED"
    assert o["totals"]["E1"]["passed"] == 2 and o["totals"]["E2"]["passed"] == 2   # tiers never mixed
    assert inv["SVO-SIM-005"]["evidence"]["E2"][0]["configuration_identity"] == "abc"
    assert inv["SVO-SIM-005"]["evidence"]["E1"][0]["configuration_identity"] == "per-test synthetic (E1)"
    assert "SVO-SIM-001" in (tmp_path / "inv.md").read_text() and "SVO-SIM-001" not in (tmp_path / "o.md").read_text()


def test_failure_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[("e2.test_b", "test_flag_modified", "failed", E2P)])
    assert rc == 1 and o["inventory"]["SVO-DEP-007"]["disposition"] == "FAIL"
    assert o["inventory"]["SVO-SIM-005"]["disposition"] == "FAIL"


def test_error_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e1=[("pkg.test.test_a", "test_one", "error", {})])
    assert rc == 1 and any("error" in p for p in o["problems"])


def test_skip_fails_and_is_inconclusive(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[("e2.test_b", "test_flag_modified", "skipped", E2P),
                                           ("e2.test_b", "test_other", "passed", E2P)])
    assert rc == 1 and o["inventory"]["SVO-DEP-007"]["disposition"] == "INCONCLUSIVE"
    assert any("skipped" in p for p in o["problems"])


def test_missing_test_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e2=[("e2.test_b", "test_other", "passed", E2P)])
    assert rc == 1 and any("missing test" in p and "test_flag*" in p for p in o["problems"])


def test_missing_e2_results_fail(tmp_path, monkeypatch):
    args = setup(tmp_path)
    (tmp_path / "junit-e2.xml").unlink()
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1
    assert any("E2 stage produced no results" in p for p in json.loads((tmp_path / "o.json").read_text())["problems"])


def test_malformed_junit_fails(tmp_path, monkeypatch):
    args = setup(tmp_path)
    (tmp_path / "build" / "pkg" / "pytest.xml").write_text("<testsuites><testcase")
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    assert R.main(args) == 1


def test_stale_results_fail(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, extra=["--not-before", "2027-01-11T00:00:00"])
    assert rc == 1 and sum("stale" in p for p in o["problems"]) == 2


def test_unknown_svo_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, claims=[{"svo": "SVO-XYZ-001", "scope": "partial", "tests": []}])
    assert rc == 1 and any("not a §32.4" in p for p in o["problems"])


def test_matrix_drift_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, matrix_rows=228)
    assert rc == 1 and any("written against 228" in p for p in o["problems"])


def test_environment_not_named_by_the_matrix_fails_unless_supporting(tmp_path, monkeypatch):
    claims = [{"svo": "SVO-DEP-007", "scope": "complete", "tests": [{"tier": "E1", "module": "pkg.test.test_a"}]}]
    rc, o = run(tmp_path, monkeypatch, claims=claims)
    assert rc == 1 and any("matrix names ['E2']" in p for p in o["problems"])


@pytest.mark.parametrize("props, fragment", [
    ({k: v for k, v in E2P.items() if k != "configuration_identity"}, "lacks evidence identity"),
    ({**E2P, "data_source": "PHYSICAL"}, "data source PHYSICAL"),
    ({**E2P, "environment": "E1"}, "labelled E1"),
])
def test_e2_identity_and_labels_are_required(tmp_path, monkeypatch, props, fragment):
    rc, o = run(tmp_path, monkeypatch, e2=[("e2.test_b", "test_flag_modified", "passed", props),
                                           ("e2.test_b", "test_other", "passed", E2P)])
    assert rc == 1 and any(fragment in p for p in o["problems"])


def test_e1_result_labelled_e2_is_refused(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, e1=[("pkg.test.test_a", "test_one", "passed", {"environment": "E2"}),
                                           ("pkg.test.test_a", "test_two", "passed", {})])
    assert rc == 1 and any("is labelled E2" in p for p in o["problems"])


def test_e2_environment_record_of_another_run_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, extra=["--run-id", "r2"])
    assert rc == 1 and any("not 'r2'" in p for p in o["problems"])


def test_missing_build_identity_fails(tmp_path, monkeypatch):
    rc, o = run(tmp_path, monkeypatch, stamp=False)
    assert rc == 1 and any("build stamp" in p for p in o["problems"])


def test_commit_under_test_must_be_the_built_commit(tmp_path, monkeypatch):
    args = setup(tmp_path) + ["--require-build-commit"]
    monkeypatch.setenv("GITHUB_SHA", "d" * 40)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("PR_HEAD_SHA", "e" * 40)
    assert R.main(args) == 1
    o = json.loads((tmp_path / "o.json").read_text())
    assert o["pull_request_head"] == "e" * 40 and o["commit_meaning"].startswith("pull-request merge commit")
    assert any("differs from the commit under test" in p for p in o["problems"])
