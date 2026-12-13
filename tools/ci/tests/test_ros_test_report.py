"""Tests of the ROS test-result summary used by the ros-workspace CI job (synthetic JUnit files)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ros_test_report as rtr  # noqa: E402


def junit(cases: str) -> str:
    return f'<?xml version="1.0"?><testsuites><testsuite name="s">{cases}</testsuite></testsuites>'


@pytest.fixture
def ws(tmp_path: Path) -> Path:
    for pkg in ('pkg_a', 'pkg_b', 'pkg_no_tests'):
        (tmp_path / 'src' / pkg).mkdir(parents=True)
        (tmp_path / 'src' / pkg / 'package.xml').write_text('<package/>')
    for pkg in ('pkg_a', 'pkg_b'):
        (tmp_path / 'src' / pkg / 'test').mkdir()
    (tmp_path / 'build' / 'pkg_a' / 'test_results' / 'pkg_a').mkdir(parents=True)
    (tmp_path / 'build' / 'pkg_a' / 'test_results' / 'pkg_a' / 'x.xunit.xml').write_text(
        junit('<testcase classname="c" name="ok"/><testcase classname="c" name="skip">'
              '<skipped message="needs hardware"/></testcase>'))
    (tmp_path / 'build' / 'pkg_a' / 'Test.xml').write_text('<Site/>')  # ctest file, not JUnit
    return tmp_path


def test_missing_results_for_a_package_with_tests_fail(ws, tmp_path):
    out = tmp_path / 's.json'
    assert rtr.main(['--workspace', str(ws), '--json', str(out)]) == 1
    summary = json.loads(out.read_text())
    assert summary['problems'] == ['pkg_b: has a test directory but produced no test results']
    assert summary['packages']['pkg_a']['skipped_cases'] == ['c::skip: needs hardware']


def test_pass_and_failure_counting(ws, tmp_path):
    (ws / 'build' / 'pkg_b').mkdir(parents=True)
    (ws / 'build' / 'pkg_b' / 'pytest.xml').write_text(junit('<testcase classname="c" name="t"/>'))
    out = tmp_path / 's.json'
    assert rtr.main(['--workspace', str(ws), '--json', str(out)]) == 0
    assert json.loads(out.read_text())['totals'] == {'tests': 3, 'failures': 0, 'errors': 0, 'skipped': 1}
    (ws / 'build' / 'pkg_b' / 'pytest.xml').write_text(
        junit('<testcase classname="c" name="t"><failure message="x"/></testcase>'))
    assert rtr.main(['--workspace', str(ws), '--json', str(out)]) == 1
    assert json.loads(out.read_text())['problems'] == ['pkg_b: 1 failures, 0 errors']


def test_no_tests_at_all_fails(tmp_path):
    (tmp_path / 'src').mkdir()
    (tmp_path / 'build').mkdir()
    assert rtr.main(['--workspace', str(tmp_path), '--json', str(tmp_path / 's.json')]) == 1


def test_configuration_identity_is_bound_when_given(ws, tmp_path):
    (ws / 'build' / 'pkg_b').mkdir(parents=True)
    (ws / 'build' / 'pkg_b' / 'pytest.xml').write_text(junit('<testcase classname="c" name="t"/>'))
    ident = tmp_path / 'identity.json'
    ident.write_text(json.dumps({'configuration_sha256': 'a' * 64, 'shared_sha256': 'b' * 64, 'host_sha256': 'c' * 64,
                                 'motion_relevant_sha256': 'd' * 64,
                                 'shared': {'accepted_calibration': {'status': 'ABSENT'},
                                            'cad_baseline': {'tag': 'billiebot-cad-ros-baseline-v1.0.0'}}}))
    out = tmp_path / 's.json'
    assert rtr.main(['--workspace', str(ws), '--json', str(out), '--configuration-identity', str(ident)]) == 0
    ci = json.loads(out.read_text())['configuration_identity']
    assert ci['configuration_sha256'] == 'a' * 64 and ci['calibration'] == 'ABSENT'


def _ok_ws(ws: Path) -> Path:
    (ws / 'build' / 'pkg_b').mkdir(parents=True, exist_ok=True)
    (ws / 'build' / 'pkg_b' / 'pytest.xml').write_text(junit('<testcase classname="c" name="ok"/>'))
    return ws


def test_e2_tier_is_summarized_separately(ws, tmp_path):
    e2 = tmp_path / 'junit-e2.xml'
    e2.write_text(junit('<testcase classname="e2.test_x" name="a"/><testcase classname="e2.test_x" name="b"/>'))
    out = tmp_path / 's.json'
    assert rtr.main(['--workspace', str(_ok_ws(ws)), '--e2-junit', str(e2), '--json', str(out)]) == 0
    s = json.loads(out.read_text())
    assert s['e2']['tests'] == 2 and s['totals']['tests'] == 3  # E1 totals exclude E2
    assert s['e2']['modules'] == {'e2.test_x': {'tests': 2, 'failures': 0, 'errors': 0, 'skipped': 0}}


@pytest.mark.parametrize('content, fragment', [
    (None, 'no JUnit result file'),
    ('<testsuites/>', 'no test ran'),
    ('<testsuites><testcase', 'malformed'),
    (junit('<testcase classname="e2.t" name="a"><failure/></testcase>'), '1 failures'),
    (junit('<testcase classname="e2.t" name="a"><skipped/></testcase>'), 'never skipped'),
])
def test_e2_problems_fail_the_run(ws, tmp_path, content, fragment):
    e2 = tmp_path / 'junit-e2.xml'
    if content is not None:
        e2.write_text(content)
    out = tmp_path / 's.json'
    assert rtr.main(['--workspace', str(_ok_ws(ws)), '--e2-junit', str(e2), '--json', str(out)]) == 1
    assert any(fragment in p for p in json.loads(out.read_text())['problems'])
