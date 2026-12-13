#!/usr/bin/env python3
"""Summarize the ROS workspace test results of one CI run (#104; ICP §8.4, §18.3).

Reads every JUnit XML file that `colcon test` left under the workspace build directory, counts
tests, failures, errors and skips per package, and fails when:

  * any test failed or errored;
  * a package that has a `test/` directory produced no test results (a silently skipped suite);
  * no test ran at all.

Skipped tests are listed by name with their reason so that a skip is never silent.

With `--e2-junit` the E2 mocked-integration results (INC-2) are summarized as a SEPARATE tier from
their own JUnit file, never merged with E1: the run also fails when that file is missing, holds no
test, or has a failed, errored or skipped test (E2 tests are never skipped).

Writes a JSON evidence summary (bound to commit, environment and image identity) and a Markdown
table for the CI job summary. Standard library only.

    python3 tools/ci/ros_test_report.py --workspace billiebot_ws --identity image-identity.json \
        --json ros-test-summary.json --markdown summary.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def parse_results(build_dir: Path) -> dict[str, dict]:
    """Per package: tests, failures, errors, skipped, skipped_cases, files."""
    out: dict[str, dict] = {}
    for xml in sorted(build_dir.rglob('*.xml')):
        rel = xml.relative_to(build_dir)
        if len(rel.parts) < 2:
            continue
        try:
            root = ET.parse(xml).getroot()
        except ET.ParseError:
            continue
        if root.tag not in ('testsuite', 'testsuites'):
            continue
        pkg = out.setdefault(rel.parts[0], {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0,
                                            'skipped_cases': [], 'files': []})
        pkg['files'].append(str(rel))
        for case in root.iter('testcase'):  # each case once, however suites are nested
            pkg['tests'] += 1
            if case.find('failure') is not None:
                pkg['failures'] += 1
            elif case.find('error') is not None:
                pkg['errors'] += 1
            elif (sk := case.find('skipped')) is not None:
                pkg['skipped'] += 1
                pkg['skipped_cases'].append(
                    f"{case.get('classname', '')}::{case.get('name', '')}: {sk.get('message', '')}".strip())
    return out


def packages_with_tests(src_dir: Path) -> list[str]:
    return sorted(p.parent.name for p in src_dir.glob('*/package.xml') if (p.parent / 'test').is_dir())


def evaluate(results: dict[str, dict], expected: list[str]) -> list[str]:
    problems = []
    for name in expected:
        if results.get(name, {}).get('tests', 0) == 0:
            problems.append(f'{name}: has a test directory but produced no test results')
    for name, r in sorted(results.items()):
        if r['failures'] or r['errors']:
            problems.append(f"{name}: {r['failures']} failures, {r['errors']} errors")
    if sum(r['tests'] for r in results.values()) == 0:
        problems.append('no test ran')
    return problems


def parse_e2(path: Path) -> tuple[dict, list[str]]:
    """The E2 tier from its own JUnit file: totals per test module, and problems."""
    tier = {'file': path.name, 'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0, 'skipped_cases': [], 'modules': {}}
    if not path.exists():
        return tier, ['E2: no JUnit result file (the E2 stage did not produce results)']
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return tier, ['E2: malformed JUnit result file']
    for case in root.iter('testcase'):
        mod = tier['modules'].setdefault(case.get('classname', ''), {'tests': 0, 'failures': 0, 'errors': 0, 'skipped': 0})
        for t in (tier, mod):
            t['tests'] += 1
        kind = ('failures' if case.find('failure') is not None else 'errors' if case.find('error') is not None
                else 'skipped' if case.find('skipped') is not None else None)
        if kind:
            tier[kind] += 1
            mod[kind] += 1
        if kind == 'skipped':
            tier['skipped_cases'].append(f"{case.get('classname', '')}::{case.get('name', '')}")
    problems = []
    if tier['tests'] == 0:
        problems.append('E2: no test ran')
    if tier['failures'] or tier['errors']:
        problems.append(f"E2: {tier['failures']} failures, {tier['errors']} errors")
    if tier['skipped']:
        problems.append(f"E2: {tier['skipped']} skipped (E2 tests are never skipped): {tier['skipped_cases']}")
    return tier, problems


def e2_markdown(tier: dict) -> list[str]:
    lines = ['', '### Mocked-integration tests (E2)', '', '| Module | Tests | Failures | Errors | Skipped |',
             '|---|---:|---:|---:|---:|']
    for name, m in sorted(tier['modules'].items()):
        lines.append(f"| {name} | {m['tests']} | {m['failures']} | {m['errors']} | {m['skipped']} |")
    lines.append(f"| **Total** | **{tier['tests']}** | **{tier['failures']}** | **{tier['errors']}** | **{tier['skipped']}** |")
    return lines


def _config_sha(header: dict) -> str:
    ci = header.get('configuration_identity')
    return ci.get('configuration_sha256', '?') if isinstance(ci, dict) else str(ci)


def markdown(results: dict[str, dict], problems: list[str], header: dict, e2: dict | None = None) -> str:
    lines = ['### ROS workspace tests (E1)', '',
             f"Commit `{header.get('commit')}` · environment {header['environment']} · "
             f"image `{header.get('image', {}).get('id', 'not recorded')}` "
             f"({header.get('image', {}).get('architecture', '?')}) · configuration "
             f"`{_config_sha(header)}`", '',
             '| Package | Tests | Failures | Errors | Skipped |', '|---|---:|---:|---:|---:|']
    for name, r in sorted(results.items()):
        lines.append(f"| {name} | {r['tests']} | {r['failures']} | {r['errors']} | {r['skipped']} |")
    t = {k: sum(r[k] for r in results.values()) for k in ('tests', 'failures', 'errors', 'skipped')}
    lines.append(f"| **Total** | **{t['tests']}** | **{t['failures']}** | **{t['errors']}** | **{t['skipped']}** |")
    skipped = [c for r in results.values() for c in r['skipped_cases']]
    if skipped:
        lines += ['', 'Skipped tests (with reasons):', ''] + [f'- `{c}`' for c in skipped]
    if e2 is not None:
        lines += e2_markdown(e2)
    lines += ['', '**Result: ' + ('FAIL**' if problems else 'PASS**')] + [f'- {p}' for p in problems]
    return '\n'.join(lines) + '\n'


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--workspace', type=Path, required=True)
    ap.add_argument('--identity', type=Path, help='JSON describing the image and environment')
    ap.add_argument('--configuration-identity', type=Path,
                    help='identity.json written by resolve_config for the repository configuration')
    ap.add_argument('--e2-junit', type=Path, help='JUnit file of the E2 stage (a separate tier)')
    ap.add_argument('--json', type=Path, required=True)
    ap.add_argument('--markdown', type=Path)
    a = ap.parse_args(argv)

    results = parse_results(a.workspace / 'build')
    expected = packages_with_tests(a.workspace / 'src')
    problems = evaluate(results, expected)
    e2 = None
    if a.e2_junit is not None:
        e2, e2_problems = parse_e2(a.e2_junit)
        problems += e2_problems
    header = {
        'environment': 'E1',
        'commit': os.environ.get('GITHUB_SHA'),
        'ref': os.environ.get('GITHUB_REF'),
        'event': os.environ.get('GITHUB_EVENT_NAME'),
        'run': (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/"
                f"{os.environ['GITHUB_RUN_ID']}" if os.environ.get('GITHUB_RUN_ID') else None),
        'generated_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
        'configuration_identity': 'not established',
        'configuration_identity_scope': 'the repository configuration resolved by this run; E2 results carry their own',
        'firmware_identity': 'not applicable (E1: no device)',
    }
    if a.identity and a.identity.exists():
        header.update(json.loads(a.identity.read_text(encoding='utf-8')))
    if a.configuration_identity and a.configuration_identity.exists():
        ident = json.loads(a.configuration_identity.read_text(encoding='utf-8'))
        header['configuration_identity'] = {
            k: ident[k] for k in ('configuration_sha256', 'shared_sha256', 'host_sha256', 'motion_relevant_sha256')}
        header['configuration_identity']['calibration'] = ident['shared']['accepted_calibration']['status']
        header['configuration_identity']['cad_baseline'] = ident['shared']['cad_baseline']['tag']
    summary = {**header, 'packages_with_test_directories': expected, 'packages': results,
               'totals': {k: sum(r[k] for r in results.values()) for k in ('tests', 'failures', 'errors', 'skipped')},
               'e2': e2, 'problems': problems, 'result': 'FAIL' if problems else 'PASS'}
    a.json.write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    md = markdown(results, problems, header, e2)
    if a.markdown:
        a.markdown.write_text(md, encoding='utf-8')
    print(md)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
