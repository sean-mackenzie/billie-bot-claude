#!/usr/bin/env python3
"""Per-SVO verification evidence report of one CI run (#104; ICP §8.4, §18; SW §31.5, §32.4, §32.8).

Inputs:
  * the SW §32.4 requirements verification matrix, parsed from the System and Software Design
    (one verification objective per requirement row; SVO-<area>-<n> for V2-<area>-<n>);
  * tools/ci/svo_evidence_map.yaml: which tests are evidence for which SVO, in which environment,
    with what scope (a static declaration of claims; it holds no status and is not a backlog);
  * the JUnit results of this run, per environment tier and never mixed: E1 from the colcon build
    directory (and the CI tooling tests), E2 from the E2 stage's own JUnit file;
  * identity: commit under test, pull-request head, build stamp, image, repository configuration.

Every SVO of the matrix gets a disposition:
  PASS          every evidence test passed and the claim covers the objective in the environments
                the matrix names for it (an `outstanding` note may still list other evidence)
  PARTIAL       every evidence test passed; the claim covers part of the objective only
  FAIL          an evidence test failed or errored
  INCONCLUSIVE  an evidence test was skipped, or its evidence identity is incomplete
  UNVERIFIED    no evidence in this run (unclaimed, or declared outstanding)

The run FAILS (exit 1) on: a failed, errored or skipped evidence test; a map selector matching no
test (missing test); a malformed or stale JUnit file; an SVO in the map that is not in the matrix;
evidence in an environment the matrix does not name (unless marked supporting); an E2 result
without its environment, data source or configuration identity property, or labelled PHYSICAL; an
E2 environment record from another run; a matrix whose row count differs from the map's.

Standard library plus PyYAML (for the map).

    python3 tools/ci/svo_report.py --repo . --e1-build billiebot_ws/build --e1-junit tools.xml \
        --e2-junit out/junit-e2.xml --e2-environment out/e2-environment.json --json svo.json --markdown svo.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import yaml

DESIGN = "docs/design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md"
MAP = "tools/ci/svo_evidence_map.yaml"
DISPOSITIONS = ("PASS", "PARTIAL", "FAIL", "INCONCLUSIVE", "UNVERIFIED")
NON_PHYSICAL = ("MOCK", "SIMULATED", "REPLAY")
E2_REQUIRED = ("environment", "data_source", "configuration_identity", "raw_ref")
ROW = re.compile(r"^\|\s*(V2-([A-Z]+)-(\d{3}))\s*\|(.*)$")


# ---------------------------------------------------------------------------------- matrix
def parse_matrix(text: str) -> dict[str, dict[str, Any]]:
    """Rows of SW §32.4: SVO id -> requirement, objective, methods, environments, status."""
    start = text.find("### 32.4 ")
    end = text.find("### 32.5 ", start)
    if start < 0 or end < 0:
        raise ValueError("SW §32.4 not found in the design document")
    rows: dict[str, dict[str, Any]] = {}
    for line in text[start:end].splitlines():
        m = ROW.match(line.strip())
        if not m:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 9:
            raise ValueError(f"matrix row {m.group(1)} has {len(cells)} cells, expected 9")
        svo = f"SVO-{m.group(2)}-{m.group(3)}"
        if svo in rows:
            raise ValueError(f"duplicate matrix row {m.group(1)}")
        rows[svo] = {"requirement": m.group(1), "objective": cells[1], "methods": cells[2],
                     "environments": re.findall(r"E[1-7]", cells[3]), "matrix_status": cells[7]}
    return rows


# ----------------------------------------------------------------------------------- junit
def _cases(path: Path, problems: list[str], not_before: dt.datetime | None, label: str) -> list[dict[str, Any]]:
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        problems.append(f"{label}: malformed or unreadable JUnit file {path.name} ({type(exc).__name__})")
        return []
    if root.tag not in ("testsuite", "testsuites"):
        problems.append(f"{label}: {path.name} is not a JUnit report")
        return []
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    out = []
    for s in suites:
        ts = s.get("timestamp")
        if not_before is not None:
            try:
                t = dt.datetime.fromisoformat(ts) if ts else None
            except ValueError:
                t = None
            if t is None:
                problems.append(f"{label}: {path.name} has no valid timestamp; freshness cannot be shown")
            else:
                t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
                if t < not_before:
                    problems.append(f"{label}: {path.name} is stale (timestamp {ts} before this run)")
        for c in s.iter("testcase"):
            outcome = ("failed" if c.find("failure") is not None else "error" if c.find("error") is not None
                       else "skipped" if c.find("skipped") is not None else "passed")
            props = {p.get("name"): p.get("value") for p in c.iter("property")}
            out.append({"classname": c.get("classname", ""), "name": c.get("name", ""), "outcome": outcome,
                        "properties": props, "file": path.name})
    return out


def load_results(e1_build: Path | None, e1_junit: list[Path], e2_junit: Path | None, problems: list[str],
                 not_before: dt.datetime | None) -> dict[str, list[dict[str, Any]]]:
    tiers: dict[str, list[dict[str, Any]]] = {"E1": [], "E2": []}
    if e1_build is not None:
        files = sorted(e1_build.glob("*/pytest.xml")) + sorted(e1_build.glob("*/test_results/**/*.xml"))
        for f in files:
            tiers["E1"] += _cases(f, problems, not_before, "E1")
    for f in e1_junit:
        tiers["E1"] += _cases(f, problems, not_before, "E1")
    if e2_junit is not None:
        if not e2_junit.exists():
            problems.append("E2: no JUnit result file (the E2 stage produced no results)")
        else:
            tiers["E2"] = _cases(e2_junit, problems, not_before, "E2")
    for c in tiers["E1"]:
        if c["properties"].get("environment") not in (None, "E1"):
            problems.append(f"E1 result {c['classname']}::{c['name']} is labelled {c['properties']['environment']}")
    for c in tiers["E2"]:
        p = c["properties"]
        missing = [k for k in E2_REQUIRED if not p.get(k)]
        if missing:
            problems.append(f"E2 result {c['classname']}::{c['name']} lacks evidence identity {missing}")
        elif p["environment"] != "E2":
            problems.append(f"E2 result {c['classname']}::{c['name']} is labelled {p['environment']}")
        elif p["data_source"] not in NON_PHYSICAL:
            problems.append(f"E2 result {c['classname']}::{c['name']} has data source {p['data_source']}")
    return tiers


# ------------------------------------------------------------------------------------- map
def _select(cases: list[dict[str, Any]], sel: dict[str, Any]) -> list[dict[str, Any]]:
    mod = sel["module"]
    pats = sel.get("cases") or ["*"]
    return [c for c in cases if c["classname"] == mod
            and any(fnmatch.fnmatchcase(c["name"], p) or fnmatch.fnmatchcase(c["name"].split("[")[0], p) for p in pats)]


def evaluate(matrix: dict[str, dict[str, Any]], emap: dict[str, Any], tiers: dict[str, list[dict[str, Any]]],
             problems: list[str]) -> dict[str, dict[str, Any]]:
    expected_rows = emap.get("matrix", {}).get("rows")
    if expected_rows != len(matrix):
        problems.append(f"the matrix has {len(matrix)} rows; the evidence map was written against {expected_rows}")
    inventory = {svo: {**row, "svo": svo, "disposition": "UNVERIFIED", "issues": [], "scope": None,
                       "statement": "no evidence claimed in this run", "outstanding": "", "evidence": {},
                       "supporting": {}}
                 for svo, row in matrix.items()}
    seen: set[str] = set()
    for claim in emap.get("claims", []):
        svo = claim["svo"]
        if svo not in matrix:
            problems.append(f"evidence map names {svo}, which is not a §32.4 verification objective")
            continue
        if svo in seen:
            problems.append(f"evidence map has two claims for {svo}")
        seen.add(svo)
        entry = inventory[svo]
        entry.update(issues=claim.get("issues", []), scope=claim.get("scope"), statement=claim.get("statement", ""),
                     outstanding=claim.get("outstanding", ""))
        if claim.get("scope") not in ("complete", "partial", "outstanding"):
            problems.append(f"{svo}: scope must be complete, partial or outstanding")
            continue
        outcomes: list[str] = []
        for sel in claim.get("tests", []):
            tier = sel.get("tier")
            if tier not in tiers:
                problems.append(f"{svo}: unknown tier {tier!r}")
                continue
            hit = _select(tiers[tier], sel)
            label = f"{tier} {sel['module']}" + (f" {sel['cases']}" if sel.get("cases") else "")
            if not hit:
                problems.append(f"{svo}: missing test - no {label} result in this run")
                continue
            supporting = bool(sel.get("supporting")) or claim["scope"] == "outstanding"
            if not supporting and tier not in matrix[svo]["environments"]:
                problems.append(f"{svo}: {tier} evidence, but the matrix names {matrix[svo]['environments']}; "
                                "mark it supporting or correct the claim")
            bucket = entry["supporting" if supporting else "evidence"].setdefault(tier, [])
            for c in hit:
                bucket.append({"test": f"{c['classname']}::{c['name']}", "outcome": c["outcome"],
                               "configuration_identity": c["properties"].get("configuration_identity",
                                                                             "per-test synthetic (E1)" if tier == "E1" else None),
                               "data_source": c["properties"].get("data_source", "none (E1 offline)" if tier == "E1" else None),
                               "scenario_id": c["properties"].get("scenario_id"),
                               "scenario_sha256": c["properties"].get("scenario_sha256"),
                               "raw_ref": c["properties"].get("raw_ref")})
                outcomes.append(c["outcome"])
                if c["outcome"] in ("failed", "error"):
                    problems.append(f"{svo}: {c['classname']}::{c['name']} {c['outcome']}")
                elif c["outcome"] == "skipped":
                    problems.append(f"{svo}: {c['classname']}::{c['name']} was skipped")
        counted = [o for t in entry["evidence"].values() for o in (e["outcome"] for e in t)]
        if claim["scope"] == "outstanding":
            entry["disposition"] = "FAIL" if any(o in ("failed", "error") for o in outcomes) else "UNVERIFIED"
        elif any(o in ("failed", "error") for o in outcomes):
            entry["disposition"] = "FAIL"
        elif not counted or any(o == "skipped" for o in outcomes):
            entry["disposition"] = "INCONCLUSIVE"
        else:
            entry["disposition"] = "PASS" if claim["scope"] == "complete" else "PARTIAL"
    return inventory


# ---------------------------------------------------------------------------------- output
def _load_json(path: Path | None) -> Any:
    if path is None or not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def header(a: argparse.Namespace, problems: list[str]) -> dict[str, Any]:
    image = _load_json(a.image_identity) or {}
    cfg = _load_json(a.configuration_identity)
    stamp = _load_json(a.build_stamp)
    e2env = _load_json(a.e2_environment)
    if a.e2_junit is not None:
        if e2env is None:
            problems.append("E2: no environment record (e2-environment.json)")
        elif a.run_id and e2env.get("run_id") != a.run_id:
            problems.append(f"E2: environment record is from run {e2env.get('run_id')!r}, not {a.run_id!r}")
        elif not all(v.get("ok") for v in e2env.get("checks", {}).values()):
            problems.append("E2: the non-physical environment checks did not all pass")
    if stamp is None:
        problems.append("build identity: no build stamp given or found")
    h = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "commit_under_test": os.environ.get("GITHUB_SHA") or (stamp or {}).get("repository_commit", {}).get("value"),
        "commit_meaning": ("pull-request merge commit (refs/pull/N/merge)" if os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                           else "pushed or dispatched commit" if os.environ.get("GITHUB_SHA") else "local checkout"),
        "pull_request_head": os.environ.get("PR_HEAD_SHA") or None,
        "ref": os.environ.get("GITHUB_REF"),
        "run": (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
                if os.environ.get("GITHUB_RUN_ID") else None),
        "run_id": a.run_id,
        "build_identity": None if stamp is None else {
            k: stamp[k] for k in ("repository_commit", "repository_tag", "source_tree_state", "stamped_at", "detached",
                                  "shallow")},
        "image": image.get("image"), "container": image.get("container"), "runner": image.get("runner"),
        "e2_environment": e2env,
        "repository_configuration": None if cfg is None else {
            "note": "identity of the repository configuration resolved by this run; E2 results carry their own",
            **{k: cfg[k] for k in ("configuration_sha256", "shared_sha256", "host_sha256", "motion_relevant_sha256")},
            "cad_baseline": cfg["shared"]["cad_baseline"], "calibration": cfg["shared"]["accepted_calibration"]["status"],
            "pqr": cfg["status"]["qualification"]["record_status"]},
        "firmware_identity": "NOT_ESTABLISHED (E1/E2: no device; never taken from source or a simulator)",
        "environments": {"E1": "offline unit and interface tests (colcon test; CI tooling tests)",
                         "E2": "mocked integration: device simulators on PTYs and real ROS processes, data source MOCK"},
    }
    if h["build_identity"] and h["commit_under_test"] and a.require_build_commit:
        if h["build_identity"]["repository_commit"].get("value") != h["commit_under_test"]:
            problems.append("build identity commit differs from the commit under test")
    return h


def markdown(h: dict[str, Any], inventory: dict[str, dict[str, Any]], problems: list[str], full: bool) -> str:
    counts = {d: sum(1 for e in inventory.values() if e["disposition"] == d) for d in DISPOSITIONS}
    b = h.get("build_identity") or {}
    lines = ["### Verification objectives (SW §32.4) - evidence of this run", "",
             f"Commit under test `{h['commit_under_test']}` ({h['commit_meaning']}) · PR head `{h['pull_request_head']}` · "
             f"build `{(b.get('repository_commit') or {}).get('value')}` tree "
             f"`{(b.get('source_tree_state') or {}).get('value')}` tag `{(b.get('repository_tag') or {}).get('value') or (b.get('repository_tag') or {}).get('status')}` · "
             f"image `{(h.get('image') or {}).get('id')}` ({(h.get('image') or {}).get('architecture')}) · firmware identity "
             f"{h['firmware_identity'].split(' ')[0]}", "",
             "Dispositions: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + f" (of {len(inventory)})", "",
             "| SVO | Requirement | Issues | Env. (matrix) | Disposition | E1 | E2 | Statement / outstanding |",
             "|---|---|---|---|---|---:|---:|---|"]
    for svo, e in inventory.items():
        if not full and e["scope"] is None:
            continue
        n = {t: f"{sum(1 for x in e['evidence'].get(t, []) if x['outcome'] == 'passed')}/{len(e['evidence'].get(t, []))}"
             for t in ("E1", "E2")}
        sup = sum(len(v) for v in e["supporting"].values())
        text = e["statement"] + (f" Outstanding: {e['outstanding']}" if e["outstanding"] else "")
        text += f" (+{sup} supporting)" if sup else ""
        lines.append(f"| {svo} | {e['requirement']} | {', '.join(f'#{i}' for i in e['issues'])} | "
                     f"{', '.join(e['environments'])} | **{e['disposition']}** | {n['E1']} | {n['E2']} | "
                     f"{text.replace('|', '/')} |")
    if not full:
        lines += ["", f"The other {sum(1 for e in inventory.values() if e['scope'] is None)} objectives are UNVERIFIED "
                      "in this run (no claim); the complete inventory is in the evidence artifact."]
    lines += ["", "**Result: " + ("FAIL**" if problems else "PASS**")] + [f"- {p}" for p in problems]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--map", type=Path)
    ap.add_argument("--e1-build", type=Path, help="colcon build directory (E1 pytest.xml files)")
    ap.add_argument("--e1-junit", type=Path, action="append", default=[], help="further E1 JUnit files")
    ap.add_argument("--e2-junit", type=Path)
    ap.add_argument("--e2-environment", type=Path)
    ap.add_argument("--image-identity", type=Path)
    ap.add_argument("--configuration-identity", type=Path)
    ap.add_argument("--build-stamp", type=Path)
    ap.add_argument("--run-id", default=os.environ.get("E2_RUN_ID") or None)
    ap.add_argument("--not-before", help="ISO time: older JUnit files are stale")
    ap.add_argument("--require-build-commit", action="store_true",
                    help="fail when the build stamp's commit is not the commit under test")
    ap.add_argument("--json", type=Path, required=True)
    ap.add_argument("--markdown", type=Path)
    ap.add_argument("--inventory-markdown", type=Path, help="complete 228-row inventory in Markdown")
    a = ap.parse_args(argv)

    problems: list[str] = []
    matrix = parse_matrix((a.repo / DESIGN).read_text(encoding="utf-8"))
    emap = yaml.safe_load((a.map or a.repo / MAP).read_text(encoding="utf-8"))
    nb = None
    if a.not_before:
        nb = dt.datetime.fromisoformat(a.not_before)
        nb = nb if nb.tzinfo else nb.replace(tzinfo=dt.timezone.utc)
    tiers = load_results(a.e1_build, a.e1_junit, a.e2_junit, problems, nb)
    if not tiers["E1"]:
        problems.append("E1: no results")
    inventory = evaluate(matrix, emap, tiers, problems)
    h = header(a, problems)
    report = {**h, "problems": problems, "result": "FAIL" if problems else "PASS",
              "totals": {t: {o: sum(1 for c in cs if c["outcome"] == o) for o in ("passed", "failed", "error", "skipped")}
                         for t, cs in tiers.items()},
              "dispositions": {d: sorted(s for s, e in inventory.items() if e["disposition"] == d) for d in DISPOSITIONS},
              "inventory": inventory}
    a.json.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    md = markdown(h, inventory, problems, full=False)
    if a.markdown:
        a.markdown.write_text(md, encoding="utf-8")
    if a.inventory_markdown:
        a.inventory_markdown.write_text(markdown(h, inventory, problems, full=True), encoding="utf-8")
    print(md)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
