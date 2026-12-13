#!/usr/bin/env python3
"""Per-SVO verification evidence report of one CI run (#104; ICP §8.4, §18; SW §31.5, §32.4, §32.8).

Inputs:
  * the SW §32.4 requirements verification matrix, parsed from the System and Software Design
    (one verification objective per requirement row; SVO-<area>-<n> for V2-<area>-<n>);
  * tools/ci/svo_evidence_map.yaml: which tests are evidence for which SVO, in which environment,
    with what scope (a static declaration of claims; it holds no status and is not a backlog);
  * the JUnit results of this run, per environment tier and never mixed: E1 from the colcon build
    directory (and the CI tooling tests), E2 from the E2 stage's own JUnit file, whose raw evidence
    (run directories) lies under the E2 output directory;
  * identity: commit under test, pull-request head, build stamp, image, repository configuration.

Every SVO of the matrix gets a disposition:
  PASS          every required selector matched valid, passing evidence in every environment the
                claim requires, and the claim covers the objective's acceptance criterion
  PARTIAL       as PASS, but the claim covers part of the objective only
  FAIL          an evidence (or supporting) test failed or errored
  INCONCLUSIVE  evidence is missing (a required case or a required environment), skipped, or its
                identity is missing, malformed or inconsistent with its raw evidence
  UNVERIFIED    no evidence in this run (unclaimed, or declared outstanding)

Evidence identity checked for each result used:
  E2  environment E2; a non-physical data source; configuration identity (a SHA-256, host=SHA-256
      pairs for several hosts, or NOT_APPLICABLE with its reason); the run id of this run; a raw
      reference that resolves to a directory INSIDE the E2 output directory whose evidence.json equals
      the JUnit properties; scenario identities and data sources equal to those the simulators
      recorded there; runtime identity artifacts exactly as declared by runtime_identity_artifacts
      (host=path pairs, or NONE / NOT_APPLICABLE with the reason): each declared artifact present,
      well formed, naming its host and the result's data source, establishing the configuration
      identity the result declares for that host; no undeclared artifact; no host twice.
  E1  no environment label other than E1; a configuration identity recorded by the test (valid as
      above), or - only where the map's selector declares it - NOT_APPLICABLE with the reason.

The run FAILS (exit 1) on any of: a failed, errored or skipped result of a claimed test; a required
case or environment without evidence; invalid evidence identity (of any E2 result, claimed or not);
a malformed or stale JUnit file; an SVO in the map that is not in the matrix; an inconsistent claim;
a missing, foreign or failed E2 environment record; a missing or malformed build stamp; with
--require-ci-identity, a missing or malformed image or repository-configuration identity; with
--require-build-commit, a build commit other than the commit under test; a matrix whose row count
differs from the map's.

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
MAP_FORMAT = "billiebot.svo_evidence_map/2"
DISPOSITIONS = ("PASS", "PARTIAL", "FAIL", "INCONCLUSIVE", "UNVERIFIED")
TIERS = ("E1", "E2")
ENVIRONMENTS = tuple(f"E{i}" for i in range(1, 8))
NON_PHYSICAL = ("MOCK", "SIMULATED", "REPLAY")
E2_REQUIRED = ("environment", "data_source", "configuration_identity", "raw_ref", "run_id", "runtime_identity_artifacts")
NO_IDENTITY = ("NONE:", "NOT_APPLICABLE:")           # runtime_identity_artifacts: none published, with the reason
HOST_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
ROW = re.compile(r"^\|\s*(V2-([A-Z]+)-(\d{3}))\s*\|(.*)$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
LABELLED = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.#-]*=[0-9a-f]{64}$")
NOT_APPLICABLE = "NOT_APPLICABLE: "
RUNTIME_IDENTITY_FORMAT = "billiebot.runtime_identity/1"
SIM_ENDPOINT_FORMAT = "billiebot.sim_endpoint/1"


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


# ------------------------------------------------------------------------ identity values
def configuration_identity_problem(value: Any) -> str | None:
    """Why `value` is not a valid configuration identity property (None when it is)."""
    if not isinstance(value, str) or not value:
        return "no configuration identity"
    if value.startswith(NOT_APPLICABLE):
        return None if value[len(NOT_APPLICABLE):].strip() else "NOT_APPLICABLE without a reason"
    if HEX64.match(value):
        return None
    parts = value.split(";")
    if len(parts) > 1 and all(LABELLED.match(p) for p in parts):
        labels = [p.split("=", 1)[0] for p in parts]
        return None if len(set(labels)) == len(labels) else "a host is named twice"
    return f"configuration identity {value[:40]!r} is neither a SHA-256, host=SHA-256 pairs nor NOT_APPLICABLE"


def labelled_identities(value: str) -> dict[str, str] | None:
    if HEX64.match(value) or value.startswith(NOT_APPLICABLE):
        return None
    return dict(p.split("=", 1) for p in value.split(";"))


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
                        "properties": props, "file": path.name, "invalid": []})
    return out


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _raw_artifacts(run: Path) -> tuple[list[dict[str, Any]], dict[Path, dict[str, Any]]]:
    """(simulator scenario records found at depth <= 2, runtime identity artifacts found anywhere in the run
    directory by path). Symbolic links are not followed."""
    scenarios, identities = [], {}
    for f in sorted(list(run.glob("*.json")) + list(run.glob("*/*.json"))):
        if f.is_symlink():
            continue
        doc = _json(f)
        if isinstance(doc, dict) and isinstance(doc.get("scenario"), dict) and doc.get("format") != RUNTIME_IDENTITY_FORMAT \
                and (doc.get("format") == SIM_ENDPOINT_FORMAT or f.name == "summary.json"):
            scenarios.append(doc["scenario"])
    for f in sorted(run.rglob("*.json")):
        if f.is_symlink() or not f.is_file():
            continue
        doc = _json(f)
        if isinstance(doc, dict) and doc.get("format") == RUNTIME_IDENTITY_FORMAT:
            identities[f.resolve()] = doc
    return scenarios, identities


def declared_identity_artifacts(value: str) -> tuple[dict[str, str] | None, str | None]:
    """The runtime identity artifacts an E2 result declares: ({host: path relative to its run directory}, None),
    ({}, None) for NONE / NOT_APPLICABLE with a reason, or (None, why) when the declaration is malformed."""
    if value.startswith(NO_IDENTITY):
        reason = value.split(":", 1)[1].strip()
        return ({}, None) if reason else (None, "runtime_identity_artifacts: no reason given for publishing none")
    out: dict[str, str] = {}
    for part in value.split(";"):
        host, sep, rel = part.partition("=")
        rp = Path(rel)
        if not sep or not HOST_ID.match(host) or not rel or rp.is_absolute() or ".." in rp.parts:
            return None, f"runtime_identity_artifacts {value[:60]!r} is not host=relative-path pairs or NONE/NOT_APPLICABLE"
        if host in out:
            return None, f"runtime_identity_artifacts names host {host} twice"
        out[host] = rel
    return out, None


def _identity_artifact_problems(run: Path, p: dict[str, str], declared: dict[str, str],
                                found: dict[Path, dict[str, Any]]) -> tuple[list[str], dict[str, str]]:
    """Every declared host's artifact exists in this run directory, is well formed, names that host and the
    result's data source, and establishes a configuration identity; no other artifact exists; no host twice.
    Returns (problems, {host: configuration identity of its artifact})."""
    bad, observed = [], {}
    declared_paths = {}
    root = run.resolve()
    for host, rel in declared.items():
        f = run / rel
        try:
            inside = f.resolve().is_relative_to(root)
        except OSError:
            inside = False
        if not inside or f.is_symlink():
            bad.append(f"runtime identity artifact of host {host} ({rel}) is not a file of this run directory")
            continue
        declared_paths[f.resolve()] = host
        if not f.is_file():
            bad.append(f"runtime identity artifact of host {host} ({rel}) is missing")
            continue
        doc = _json(f)
        if not isinstance(doc, dict) or doc.get("format") != RUNTIME_IDENTITY_FORMAT:
            bad.append(f"runtime identity artifact of host {host} ({rel}) is unreadable or malformed")
            continue
        if doc.get("host") != host:
            bad.append(f"runtime identity artifact {rel} names host {doc.get('host')!r}, declared {host}")
        if doc.get("data_source") != p["data_source"]:
            bad.append(f"runtime identity of {host} has data source {doc.get('data_source')!r}, "
                       f"the result says {p['data_source']}")
        try:
            el = doc["elements"]["configuration_identity"]
            ok = el["status"] == "ESTABLISHED" and HEX64.match(str(el["value"]))
        except (KeyError, TypeError):
            ok = False
        if not ok:
            bad.append(f"runtime identity artifact of host {host} establishes no configuration identity")
        else:
            observed[host] = el["value"]
    seen: dict[str, Path] = {}
    for path, doc in found.items():
        h = doc.get("host")
        if path not in declared_paths:
            bad.append(f"unexpected runtime identity artifact {path.relative_to(root) if path.is_relative_to(root) else path.name}"
                       f" (host {h!r}) not declared by the result")
        if h in seen:
            bad.append(f"ambiguous runtime identity: host {h!r} has more than one artifact")
        seen[h] = path
    return bad, observed


def validate_e2(c: dict[str, Any], e2_out: Path | None, run_id: str | None) -> list[str]:
    """Problems with one E2 result's evidence identity and raw evidence (empty: valid)."""
    p = c["properties"]
    missing = [k for k in E2_REQUIRED if not p.get(k)]
    if missing:
        return [f"lacks evidence identity {missing}"]
    bad = []
    if p["environment"] != "E2":
        bad.append(f"is labelled {p['environment']}")
    if p["data_source"] not in NON_PHYSICAL:
        bad.append(f"has data source {p['data_source']}")
    why = configuration_identity_problem(p["configuration_identity"])
    if why:
        bad.append(why)
    if run_id and p["run_id"] != run_id:
        bad.append(f"belongs to run {p['run_id']!r}, not {run_id!r}")
    ids, shas = p.get("scenario_id"), p.get("scenario_sha256")
    if bool(ids) != bool(shas):
        bad.append("scenario identity incomplete (id and SHA-256 go together)")
    pairs = []
    if ids and shas:
        pairs = list(zip(ids.split(";"), shas.split(";")))
        if len(ids.split(";")) != len(shas.split(";")) or not all(HEX64.match(h) for _, h in pairs):
            bad.append("scenario identity malformed")
    # raw evidence
    ref = p["raw_ref"]
    if e2_out is None:
        return bad + ["raw evidence cannot be checked (no E2 output directory)"]
    rp = Path(ref)
    if rp.is_absolute() or ".." in rp.parts:
        return bad + [f"raw reference {ref!r} is not a path inside the E2 output directory"]
    run = (e2_out / rp)
    try:
        inside = run.resolve().is_relative_to(e2_out.resolve())
    except OSError:
        inside = False
    if not inside:
        return bad + [f"raw reference {ref!r} escapes the E2 output directory"]
    if not run.is_dir():
        return bad + [f"raw reference {ref!r} does not exist in this run's evidence"]
    ev = _json(run / "evidence.json")
    if not isinstance(ev, dict):
        return bad + ["raw evidence has no readable evidence.json"]
    if ev != p:
        diff = sorted(k for k in set(ev) | set(p) if ev.get(k) != p.get(k))
        bad.append(f"JUnit properties differ from the raw evidence.json in {diff}")
    scenarios, found = _raw_artifacts(run)
    recorded = {(s.get("scenario_id"), s.get("scenario_sha256")) for s in scenarios}
    for pair in pairs:
        if pair not in recorded:
            bad.append(f"scenario {pair[0]} ({pair[1][:12]}) was not recorded by a simulator of this run")
    for s in scenarios:
        if s.get("data_source") != p["data_source"]:
            bad.append(f"a simulator recorded data source {s.get('data_source')!r}, the result says {p['data_source']}")
    # runtime identity (INC2B-F01): the declared artifacts, exactly, and their configuration identity per host
    declared, decl_why = declared_identity_artifacts(p["runtime_identity_artifacts"])
    if declared is None:
        return bad + [decl_why]
    art_bad, observed = _identity_artifact_problems(run, p, declared, found)
    bad += art_bad
    cfg = p["configuration_identity"]
    if declared and not why:
        if cfg.startswith(NOT_APPLICABLE):
            bad.append("the result observed runtime identities but its configuration identity is NOT_APPLICABLE")
        elif HEX64.match(cfg):
            if len(declared) > 1:
                bad.append("several hosts observed: the configuration identity must name each host (host=sha;...)")
            elif observed and any(v != cfg for v in observed.values()):
                bad.append("the runtime identity artifact reports another configuration identity than the result")
        else:
            labelled = labelled_identities(cfg) or {}
            if set(labelled) != set(declared):
                bad.append(f"configuration identity names hosts {sorted(labelled)}, the observed hosts are {sorted(declared)}")
            for host, sha in labelled.items():
                if host in observed and observed[host] != sha:
                    bad.append(f"configuration identity of host {host} differs from its runtime identity artifact")
    return bad


def load_results(e1_build: Path | None, e1_junit: list[Path], e2_junit: Path | None, problems: list[str],
                 not_before: dt.datetime | None, e2_out: Path | None = None,
                 run_id: str | None = None) -> dict[str, list[dict[str, Any]]]:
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
        env = c["properties"].get("environment")
        if env not in (None, "E1"):
            c["invalid"].append(f"is labelled {env}")
            problems.append(f"E1 result {c['classname']}::{c['name']} is labelled {env}")
        cfg = c["properties"].get("configuration_identity")
        if cfg is not None:
            why = configuration_identity_problem(cfg)
            if why:
                c["invalid"].append(why)
                problems.append(f"E1 result {c['classname']}::{c['name']}: {why}")
    for c in tiers["E2"]:
        c["invalid"] = validate_e2(c, e2_out, run_id)
        for why in c["invalid"]:
            problems.append(f"E2 result {c['classname']}::{c['name']} {why}")
    return tiers


# ------------------------------------------------------------------------------------- map
def _matches(case: dict[str, Any], pattern: str) -> bool:
    """A pattern with '[' names one parametrized test exactly; otherwise it is an fnmatch pattern on
    the test name or on its base name (the part before '[', i.e. every parametrization)."""
    if "[" in pattern:
        return case["name"] == pattern
    return fnmatch.fnmatchcase(case["name"], pattern) or fnmatch.fnmatchcase(case["name"].split("[")[0], pattern)


def _select(cases: list[dict[str, Any]], module: str, pattern: str) -> list[dict[str, Any]]:
    return [c for c in cases if c["classname"] == module and _matches(c, pattern)]


def _evidence_entry(c: dict[str, Any], tier: str, sel: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    p, invalid = c["properties"], list(c["invalid"])
    cfg = p.get("configuration_identity")
    if cfg is None and tier == "E1":
        declared = sel.get("configuration")
        if isinstance(declared, str) and declared.startswith(NOT_APPLICABLE) and declared[len(NOT_APPLICABLE):].strip():
            cfg = declared
        elif declared == "recorded":
            invalid.append("records no configuration identity although its selector requires one")
        else:
            invalid.append("records no configuration identity and its selector declares no NOT_APPLICABLE reason")
    return ({"test": f"{c['classname']}::{c['name']}", "outcome": c["outcome"], "configuration_identity": cfg,
             "data_source": p.get("data_source", "none (E1 offline)" if tier == "E1" else None),
             "scenario_id": p.get("scenario_id"), "scenario_sha256": p.get("scenario_sha256"),
             "raw_ref": p.get("raw_ref"), "run_id": p.get("run_id"), "invalid": invalid}, invalid)


def _claim_problems(svo: str, claim: dict[str, Any], matrix_envs: list[str]) -> list[str]:
    out = []
    scope = claim.get("scope")
    if scope not in ("complete", "partial", "outstanding"):
        return [f"{svo}: scope must be complete, partial or outstanding"]
    req = claim.get("required_environments", [])
    outst = claim.get("outstanding_environments", [])
    if not isinstance(req, list) or not isinstance(outst, list) or not set(req) | set(outst) <= set(ENVIRONMENTS):
        return [f"{svo}: required_environments and outstanding_environments must be lists of E1..E7"]
    if scope == "outstanding":
        return out
    if not req:
        out.append(f"{svo}: a {scope} claim names no required environment")
    if not set(req) <= set(TIERS):
        out.append(f"{svo}: required environments {req} include one this run cannot produce (only E1, E2)")
    if not set(req) <= set(matrix_envs):
        out.append(f"{svo}: requires {req}, but the matrix names {matrix_envs}")
    if set(req) & set(outst):
        out.append(f"{svo}: an environment is both required and outstanding")
    if scope == "complete":
        tier_envs = [e for e in matrix_envs if e in TIERS]
        if not set(tier_envs) <= set(req):
            out.append(f"{svo}: complete, but matrix environment(s) {sorted(set(tier_envs) - set(req))} of this run "
                       "are not required")
        unaccounted = sorted(set(matrix_envs) - set(req) - set(outst))
        if unaccounted:
            out.append(f"{svo}: complete, but matrix environment(s) {unaccounted} are neither required nor "
                       "declared outstanding")
    for sel in claim.get("tests", []):
        if sel.get("tier") in TIERS and not sel.get("supporting") and sel["tier"] not in req:
            out.append(f"{svo}: {sel['tier']} evidence counted, but {sel['tier']} is not a required environment "
                       "(mark it supporting or require it)")
    return out


def evaluate(matrix: dict[str, dict[str, Any]], emap: dict[str, Any], tiers: dict[str, list[dict[str, Any]]],
             problems: list[str]) -> dict[str, dict[str, Any]]:
    if emap.get("format") != MAP_FORMAT:
        problems.append(f"evidence map format is {emap.get('format')!r}, expected {MAP_FORMAT}")
    expected_rows = emap.get("matrix", {}).get("rows")
    if expected_rows != len(matrix):
        problems.append(f"the matrix has {len(matrix)} rows; the evidence map was written against {expected_rows}")
    inventory = {svo: {**row, "svo": svo, "disposition": "UNVERIFIED", "issues": [], "scope": None,
                       "statement": "no evidence claimed in this run", "outstanding": "", "required_environments": [],
                       "outstanding_environments": [], "evidence": {}, "supporting": {}, "problems": []}
                 for svo, row in matrix.items()}
    seen: set[str] = set()
    for claim in emap.get("claims", []):
        svo = claim.get("svo")
        if svo not in matrix:
            problems.append(f"evidence map names {svo}, which is not a §32.4 verification objective")
            continue
        if svo in seen:
            problems.append(f"evidence map has two claims for {svo}")
        seen.add(svo)
        entry = inventory[svo]
        entry.update(issues=claim.get("issues", []), scope=claim.get("scope"), statement=claim.get("statement", ""),
                     outstanding=claim.get("outstanding", ""),
                     required_environments=claim.get("required_environments", []),
                     outstanding_environments=claim.get("outstanding_environments", []))
        svo_problems = _claim_problems(svo, claim, matrix[svo]["environments"])
        if svo_problems and claim.get("scope") not in ("complete", "partial", "outstanding"):
            entry["problems"] = svo_problems
            entry["disposition"] = "INCONCLUSIVE"
            problems.extend(svo_problems)
            continue
        outcomes: list[str] = []
        counted: dict[str, dict[str, dict[str, Any]]] = {t: {} for t in TIERS}
        supporting: dict[str, dict[str, dict[str, Any]]] = {t: {} for t in TIERS}
        for sel in claim.get("tests", []):
            tier = sel.get("tier")
            if tier not in tiers:
                svo_problems.append(f"{svo}: unknown tier {tier!r}")
                continue
            is_support = bool(sel.get("supporting")) or claim["scope"] == "outstanding"
            for pattern in sel.get("cases") or ["*"]:
                hit = _select(tiers[tier], sel["module"], pattern)
                if not hit:
                    svo_problems.append(f"{svo}: missing test - no {tier} {sel['module']}::{pattern} result in this run")
                    continue
                for c in hit:
                    key = f"{c['classname']}::{c['name']}"
                    entry_c, invalid = _evidence_entry(c, tier, sel)
                    bucket = supporting[tier] if is_support else counted[tier]
                    if key in bucket:
                        continue                                    # overlapping selectors count a test once
                    bucket[key] = entry_c
                    outcomes.append(c["outcome"])
                    if c["outcome"] in ("failed", "error"):
                        svo_problems.append(f"{svo}: {key} {c['outcome']}")
                    elif c["outcome"] == "skipped":
                        svo_problems.append(f"{svo}: {key} was skipped")
                    for why in invalid:
                        svo_problems.append(f"{svo}: {key} evidence invalid: {why}")
        for t in TIERS:                                             # a test counted as evidence is not also supporting
            for key in counted[t]:
                supporting[t].pop(key, None)
        entry["evidence"] = {t: list(v.values()) for t, v in counted.items() if v}
        entry["supporting"] = {t: list(v.values()) for t, v in supporting.items() if v}
        if claim["scope"] != "outstanding":
            for env in entry["required_environments"]:
                if env in TIERS and not any(e["outcome"] == "passed" and not e["invalid"]
                                            for e in entry["evidence"].get(env, [])):
                    svo_problems.append(f"{svo}: required environment {env} has no valid passing evidence")
        entry["problems"] = svo_problems
        problems.extend(svo_problems)
        if any(o in ("failed", "error") for o in outcomes):
            entry["disposition"] = "FAIL"
        elif claim["scope"] == "outstanding":
            entry["disposition"] = "INCONCLUSIVE" if svo_problems else "UNVERIFIED"
        elif svo_problems:
            entry["disposition"] = "INCONCLUSIVE"
        else:
            entry["disposition"] = "PASS" if claim["scope"] == "complete" else "PARTIAL"
    return inventory


# ---------------------------------------------------------------------------------- output
def _load_json(path: Path | None) -> Any:
    if path is None or not path.exists():
        return None
    return _json(path)


def stamp_problems(stamp: Any) -> list[str]:
    """Minimal well-formedness of a build stamp used as CI identity (billiebot_common checks it fully)."""
    if not isinstance(stamp, dict) or stamp.get("format") != "billiebot.build_stamp/1":
        return ["build stamp malformed (unknown format)"]
    out = []
    c, t = stamp.get("repository_commit"), stamp.get("source_tree_state")
    if not isinstance(c, dict) or c.get("status") != "ESTABLISHED" or not HEX40.match(str(c.get("value", ""))):
        out.append("build stamp: repository commit not established as a 40-hex commit")
    if not isinstance(t, dict) or t.get("status") != "ESTABLISHED" or t.get("value") not in ("clean", "modified"):
        out.append("build stamp: source tree state not established as clean or modified")
    if not isinstance(stamp.get("repository_tag"), dict):
        out.append("build stamp: repository tag missing")
    return out


def image_problems(image: Any) -> list[str]:
    img = image.get("image") if isinstance(image, dict) else None
    if not isinstance(img, dict):
        return ["image identity missing or malformed"]
    out = []
    if not re.match(r"^sha256:[0-9a-f]{64}$", str(img.get("id", ""))):
        out.append("image identity: id is not a sha256 image id")
    if not img.get("architecture"):
        out.append("image identity: architecture missing")
    return out


def configuration_problems(cfg: Any) -> list[str]:
    if not isinstance(cfg, dict):
        return ["repository configuration identity missing or malformed"]
    out = [f"repository configuration identity: {k} is not a SHA-256"
           for k in ("configuration_sha256", "shared_sha256", "host_sha256", "motion_relevant_sha256")
           if not HEX64.match(str(cfg.get(k, "")))]
    try:
        cfg["shared"]["cad_baseline"]["tag"]
        cfg["status"]["qualification"]["record_status"]
    except (KeyError, TypeError):
        out.append("repository configuration identity: shared or status section malformed")
    return out


def header(a: argparse.Namespace, problems: list[str]) -> dict[str, Any]:
    image = _load_json(a.image_identity)
    cfg = _load_json(a.configuration_identity)
    stamp = _load_json(a.build_stamp)
    e2env = _load_json(a.e2_environment)
    if a.e2_junit is not None:
        if not isinstance(e2env, dict):
            problems.append("E2: no environment record (e2-environment.json)")
        else:
            if a.run_id and e2env.get("run_id") != a.run_id:
                problems.append(f"E2: environment record is from run {e2env.get('run_id')!r}, not {a.run_id!r}")
            checks = e2env.get("checks")
            if not isinstance(checks, dict) or not checks or not all(isinstance(v, dict) and v.get("ok") is True
                                                                     for v in checks.values()):
                problems.append("E2: the non-physical environment checks did not all pass")
    if stamp is None:
        problems.append("build identity: no build stamp given or found")
    else:
        problems.extend(stamp_problems(stamp))
    if a.require_ci_identity:
        problems.extend(image_problems(image))
        problems.extend(configuration_problems(cfg))
    image = image if isinstance(image, dict) else {}
    cfg_ok = isinstance(cfg, dict) and not configuration_problems(cfg)
    stamp_ok = isinstance(stamp, dict) and not stamp_problems(stamp)
    h = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "commit_under_test": os.environ.get("GITHUB_SHA") or ((stamp or {}).get("repository_commit") or {}).get("value")
        if stamp_ok else os.environ.get("GITHUB_SHA"),
        "commit_meaning": ("pull-request merge commit (refs/pull/N/merge)" if os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                           else "pushed or dispatched commit" if os.environ.get("GITHUB_SHA") else "local checkout"),
        "pull_request_head": os.environ.get("PR_HEAD_SHA") or None,
        "ref": os.environ.get("GITHUB_REF"),
        "run": (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
                if os.environ.get("GITHUB_RUN_ID") else None),
        "run_id": a.run_id,
        "build_identity": None if not stamp_ok else {
            k: stamp.get(k) for k in ("repository_commit", "repository_tag", "source_tree_state", "stamped_at",
                                      "detached", "shallow")},
        "image": image.get("image"), "container": image.get("container"), "runner": image.get("runner"),
        "e2_environment": e2env,
        "repository_configuration": None if not cfg_ok else {
            "note": "identity of the repository configuration resolved by this run; E2 results carry their own",
            **{k: cfg[k] for k in ("configuration_sha256", "shared_sha256", "host_sha256", "motion_relevant_sha256")},
            "cad_baseline": cfg["shared"]["cad_baseline"], "calibration": cfg["shared"].get("accepted_calibration", {}).get("status"),
            "pqr": cfg["status"]["qualification"]["record_status"]},
        "firmware_identity": "NOT_ESTABLISHED (E1/E2: no device; never taken from source or a simulator)",
        "environments": {"E1": "offline unit and interface tests (colcon test; CI tooling tests)",
                         "E2": "mocked integration: device simulators on PTYs and real ROS processes, non-physical"},
    }
    if h["build_identity"] and h["commit_under_test"] and a.require_build_commit:
        if h["build_identity"]["repository_commit"].get("value") != h["commit_under_test"]:
            problems.append("build identity commit differs from the commit under test")
    return h


def package_totals(tiers: dict[str, list[dict[str, Any]]]) -> dict[str, dict[str, dict[str, int]]]:
    """All results per tier and package (E1: first classname segment; E2: test module) - not objective counts."""
    out: dict[str, dict[str, dict[str, int]]] = {}
    for t, cs in tiers.items():
        for c in cs:
            pkg = c["classname"].split(".")[0] if t == "E1" else c["classname"]
            d = out.setdefault(t, {}).setdefault(pkg, {"passed": 0, "failed": 0, "error": 0, "skipped": 0})
            d[c["outcome"]] += 1
    return out


def markdown(h: dict[str, Any], inventory: dict[str, dict[str, Any]], problems: list[str], full: bool,
             totals: dict[str, dict[str, dict[str, int]]] | None = None) -> str:
    counts = {d: sum(1 for e in inventory.values() if e["disposition"] == d) for d in DISPOSITIONS}
    b = h.get("build_identity") or {}
    lines = ["### Verification objectives (SW §32.4) - evidence of this run", "",
             f"Commit under test `{h['commit_under_test']}` ({h['commit_meaning']}) · PR head `{h['pull_request_head']}` · "
             f"build `{(b.get('repository_commit') or {}).get('value')}` tree "
             f"`{(b.get('source_tree_state') or {}).get('value')}` tag `{(b.get('repository_tag') or {}).get('value') or (b.get('repository_tag') or {}).get('status')}` · "
             f"image `{(h.get('image') or {}).get('id')}` ({(h.get('image') or {}).get('architecture')}) · firmware identity "
             f"{h['firmware_identity'].split(' ')[0]}", "",
             "Dispositions: " + ", ".join(f"{k} {v}" for k, v in counts.items()) + f" (of {len(inventory)})", "",
             "Objective columns count DISTINCT tests used as evidence for that objective (passed/used); package "
             "totals are below and are not objective counts.", "",
             "| SVO | Requirement | Issues | Env. (matrix) | Required | Disposition | E1 evidence | E2 evidence | Statement / outstanding |",
             "|---|---|---|---|---|---|---:|---:|---|"]
    for svo, e in inventory.items():
        if not full and e["scope"] is None:
            continue
        n = {t: f"{sum(1 for x in e['evidence'].get(t, []) if x['outcome'] == 'passed' and not x['invalid'])}/"
                f"{len(e['evidence'].get(t, []))}" for t in TIERS}
        sup = sum(len(v) for v in e["supporting"].values())
        text = e["statement"] + (f" Outstanding: {e['outstanding']}" if e["outstanding"] else "")
        text += f" (+{sup} supporting)" if sup else ""
        req = ", ".join(e["required_environments"]) or "-"
        lines.append(f"| {svo} | {e['requirement']} | {', '.join(f'#{i}' for i in e['issues'])} | "
                     f"{', '.join(e['environments'])} | {req} | **{e['disposition']}** | {n['E1']} | {n['E2']} | "
                     f"{text.replace('|', '/')} |")
    if not full:
        lines += ["", f"The other {sum(1 for e in inventory.values() if e['scope'] is None)} objectives are UNVERIFIED "
                      "in this run (no claim); the complete inventory is in the evidence artifact."]
    if totals:
        lines += ["", "#### Package totals (every result of the tier)", "",
                  "| Tier | Package / module | Passed | Failed | Error | Skipped |", "|---|---|---:|---:|---:|---:|"]
        for t in TIERS:
            for pkg, d in sorted(totals.get(t, {}).items()):
                lines.append(f"| {t} | {pkg} | {d['passed']} | {d['failed']} | {d['error']} | {d['skipped']} |")
    lines += ["", "**Result: " + ("FAIL**" if problems else "PASS**")] + [f"- {p}" for p in problems]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", type=Path, default=Path("."))
    ap.add_argument("--map", type=Path)
    ap.add_argument("--e1-build", type=Path, help="colcon build directory (E1 pytest.xml files)")
    ap.add_argument("--e1-junit", type=Path, action="append", default=[], help="further E1 JUnit files")
    ap.add_argument("--e2-junit", type=Path)
    ap.add_argument("--e2-output-dir", type=Path, help="the E2 output directory (raw evidence); default: the "
                                                        "directory of --e2-junit")
    ap.add_argument("--e2-environment", type=Path)
    ap.add_argument("--image-identity", type=Path)
    ap.add_argument("--configuration-identity", type=Path)
    ap.add_argument("--build-stamp", type=Path)
    ap.add_argument("--run-id", default=os.environ.get("E2_RUN_ID") or None)
    ap.add_argument("--not-before", help="ISO time: older JUnit files are stale")
    ap.add_argument("--require-build-commit", action="store_true",
                    help="fail when the build stamp's commit is not the commit under test")
    ap.add_argument("--require-ci-identity", action="store_true",
                    help="fail when the image or repository-configuration identity is missing or malformed (CI)")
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
    e2_out = a.e2_output_dir or (a.e2_junit.parent if a.e2_junit is not None else None)
    tiers = load_results(a.e1_build, a.e1_junit, a.e2_junit, problems, nb, e2_out, a.run_id)
    if not tiers["E1"]:
        problems.append("E1: no results")
    inventory = evaluate(matrix, emap, tiers, problems)
    h = header(a, problems)
    problems = list(dict.fromkeys(problems))                   # one line per problem, first occurrence kept
    totals = package_totals(tiers)
    report = {**h, "problems": problems, "result": "FAIL" if problems else "PASS",
              "totals": {t: {o: sum(1 for c in cs if c["outcome"] == o) for o in ("passed", "failed", "error", "skipped")}
                         for t, cs in tiers.items()},
              "package_totals": totals,
              "dispositions": {d: sorted(s for s, e in inventory.items() if e["disposition"] == d) for d in DISPOSITIONS},
              "inventory": inventory}
    a.json.write_text(json.dumps(report, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    md = markdown(h, inventory, problems, full=False, totals=totals)
    if a.markdown:
        a.markdown.write_text(md, encoding="utf-8")
    if a.inventory_markdown:
        a.inventory_markdown.write_text(markdown(h, inventory, problems, full=True, totals=totals), encoding="utf-8")
    print(md)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
