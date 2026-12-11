"""Offline tests of the guard step's base selection in the CI workflow (ICP §9.7, OD-06).

The guard step's shell script is taken verbatim from .github/workflows/cad-baseline-guard.yml and
run against a scratch Git repository, with `python` replaced by a stub that records its
arguments. The guard itself is not run here and is not modified; its own tests are in
test_cad_baseline_guard.py.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
WORKFLOW = REPO / ".github" / "workflows" / "cad-baseline-guard.yml"
STEP = "CAD baseline guard (enforced mode from the policy)"

pytestmark = pytest.mark.skipif(shutil.which("git") is None or shutil.which("bash") is None,
                                reason="needs git and bash")


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _step() -> dict:
    steps = _workflow()["jobs"]["guard"]["steps"]
    return next(s for s in steps if s.get("name") == STEP)


@pytest.fixture
def scratch(tmp_path: Path) -> Path:
    """A repository with a commit and a remote-tracking origin/main, plus a recording `python`."""
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for cmd in (["git", "init", "-q"], ["git", "commit", "-q", "--allow-empty", "-m", "c"],
                ["git", "update-ref", "refs/remotes/origin/main", "HEAD"]):
        subprocess.run(cmd, cwd=repo, check=True, env=env)
    stub = tmp_path / "bin"
    stub.mkdir()
    (stub / "python").write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$GUARD_ARGS_OUT"\n')
    (stub / "python").chmod(0o755)
    return tmp_path


def run_step(scratch: Path, event: str, ref: str, base_ref: str = "", default: str = "main"):
    out = scratch / "args.txt"
    if out.exists():
        out.unlink()
    env = {**os.environ, "PATH": f"{scratch / 'bin'}{os.pathsep}{os.environ['PATH']}",
           "GUARD_ARGS_OUT": str(out), "EVENT_NAME": event, "BASE_REF": base_ref,
           "GIT_REF": ref, "DEFAULT_BRANCH": default}
    proc = subprocess.run(["bash", "-c", _step()["run"]], cwd=scratch / "repo", env=env,
                          capture_output=True, text=True)
    args = out.read_text().split("\n")[:-1] if out.exists() else None
    if args is not None:
        assert args[0] == "tools/validation/cad_baseline_guard.py"
        args = args[1:]
    return proc.returncode, args, proc.stdout + proc.stderr


def test_step_environment_comes_from_the_github_context():
    assert _step()["env"] == {
        "EVENT_NAME": "${{ github.event_name }}",
        "BASE_REF": "${{ github.base_ref }}",
        "GIT_REF": "${{ github.ref }}",
        "DEFAULT_BRANCH": "${{ github.event.repository.default_branch }}",
    }


def test_triggers_are_unchanged():
    on = _workflow()[True]  # YAML 1.1 reads the key `on` as boolean true
    assert set(on) == {"pull_request", "push", "workflow_dispatch"}
    assert on["push"] == {"branches": ["main"]}


def test_pull_request_compares_with_its_base(scratch):
    rc, args, _ = run_step(scratch, "pull_request", "refs/pull/1/merge", base_ref="main")
    assert rc == 0 and args == ["--base-ref", "origin/main", "--json", "guard-result.json"]


def test_push_to_main_keeps_main_branch_verification(scratch):
    rc, args, _ = run_step(scratch, "push", "refs/heads/main")
    assert rc == 0 and args == ["--json", "guard-result.json"]


def test_dispatch_on_main_behaves_like_main_verification(scratch):
    rc, args, _ = run_step(scratch, "workflow_dispatch", "refs/heads/main")
    assert rc == 0 and args == ["--json", "guard-result.json"]


@pytest.mark.parametrize("ref", ["refs/heads/inc1/feature", "refs/tags/some-tag"])
def test_dispatch_on_another_ref_compares_with_the_default_branch(scratch, ref):
    rc, args, out = run_step(scratch, "workflow_dispatch", ref)
    assert rc == 0 and args == ["--base-ref", "origin/main", "--json", "guard-result.json"]
    assert "guard base: origin/main" in out


@pytest.mark.parametrize("event, ref, base_ref, default", [
    ("workflow_dispatch", "refs/heads/feature", "", "develop"),   # origin/develop does not exist
    ("workflow_dispatch", "refs/heads/feature", "", ""),           # default branch unknown
    ("pull_request", "refs/pull/1/merge", "missing", "main"),      # base branch not fetched
    ("pull_request", "refs/pull/1/merge", "", "main"),             # no base supplied
    ("schedule", "refs/heads/main", "", "main"),                   # unhandled event
])
def test_fails_closed_when_the_comparison_cannot_be_established(scratch, event, ref, base_ref, default):
    rc, args, _ = run_step(scratch, event, ref, base_ref=base_ref, default=default)
    assert rc != 0
    assert args is None, "the guard must not run without its required comparison"
