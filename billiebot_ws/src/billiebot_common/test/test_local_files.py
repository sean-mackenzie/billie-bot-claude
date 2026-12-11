"""E1 tests: temporary overrides and site secrets must be local and untracked, checked against the
real Git index and ignore rules, not only by name (INC1-F04; V2-CFG-006, V2-DAT-020).

Every Git repository here is a temporary SYNTHETIC repository; the project checkout is never
modified, and no real credential is used."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

from billiebot_common.config import local_files
from billiebot_common.config.resolver import ResolutionError, ResolverInputs, resolve_configuration, write_outputs

from conftest import NOW, ovr_rec, override_file, site_doc, site_file

SECRET = "Synthetic-Secret-Value-For-E1-Tests"
OVR = {"drive.wheel_radius": ovr_rec(0.035)}


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "-C", str(repo), *args],
                   check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path) -> Path:
    r = tmp_path / "gitrepo"
    r.mkdir()
    git(r, "init", "-q")
    (r / ".gitignore").write_text("*.calibration-override.yaml\n*.secrets.yaml\n")
    git(r, "add", ".gitignore")
    git(r, "commit", "-q", "-m", "synthetic")
    return r


def errors_of(root, **kw) -> str:
    with pytest.raises(ResolutionError) as exc:
        resolve_configuration(ResolverInputs(root, now=NOW, **kw))
    return "\n".join(exc.value.errors)


def ok(root, **kw):
    return resolve_configuration(ResolverInputs(root, now=NOW, **kw))


# ------------------------------------------------------------------ overrides
def test_ignored_untracked_override_in_a_repository_is_accepted(full_root, repo):
    ovr = override_file(repo, OVR)
    assert ok(full_root, override=ovr).effective["drive.wheel_radius"]["layer"] == "temporary_override"


def test_tracked_override_is_refused(full_root, repo):
    """Regression of INC1-F04: a correctly named override that is committed was accepted."""
    ovr = override_file(repo, OVR)
    git(repo, "add", "-f", ovr.name)
    git(repo, "commit", "-q", "-m", "tracked override")
    assert "is tracked or staged in Git" in errors_of(full_root, override=ovr)


def test_staged_override_is_refused(full_root, repo):
    ovr = override_file(repo, OVR)
    git(repo, "add", "-f", ovr.name)
    assert "is tracked or staged in Git" in errors_of(full_root, override=ovr)


def test_badly_named_override_in_a_repository_is_refused(full_root, repo):
    ovr = override_file(repo, OVR, name="override.yaml")
    assert "not named *.calibration-override.yaml" in errors_of(full_root, override=ovr)


def test_untracked_but_not_ignored_override_is_refused(full_root, repo):
    (repo / ".gitignore").write_text("*.secrets.yaml\n")
    ovr = override_file(repo, OVR)
    assert "is not ignored by Git" in errors_of(full_root, override=ovr)


def test_external_override_is_accepted(full_root, tmp_path):
    ext = override_file(tmp_path / "home" / ".config" / "billiebot", OVR, name="anything.yaml")
    assert local_files.git_worktree_of(ext) is None
    assert ok(full_root, override=ext).effective["drive.wheel_radius"]["value"] == 0.035


def test_tracking_status_that_cannot_be_established_is_refused(full_root, tmp_path, monkeypatch):
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / ".git").write_text("gitdir: /nonexistent/synthetic\n")
    ovr = override_file(broken, OVR)
    assert "tracking status cannot be established" in errors_of(full_root, override=ovr)


def test_missing_git_is_never_taken_as_untracked(full_root, repo, monkeypatch):
    ovr = override_file(repo, OVR)
    monkeypatch.setenv("PATH", str(repo / "no-bin"))
    assert "tracking status cannot be established" in errors_of(full_root, override=ovr)


def test_symlink_to_a_tracked_override_is_refused(full_root, repo, tmp_path):
    tracked = override_file(repo, OVR)
    git(repo, "add", "-f", tracked.name)
    link = tmp_path / "outside.calibration-override.yaml"
    os.symlink(tracked, link)
    assert "is tracked or staged in Git" in errors_of(full_root, override=link)


def test_tracked_symlink_to_an_external_override_is_refused(full_root, repo, tmp_path):
    ext = override_file(tmp_path / "ext", OVR)
    link = repo / "link.calibration-override.yaml"
    os.symlink(ext, link)
    git(repo, "add", "-f", link.name)
    assert "is tracked or staged in Git" in errors_of(full_root, override=link)


def test_dotdot_path_to_a_tracked_override_is_refused(full_root, repo):
    tracked = override_file(repo, OVR)
    git(repo, "add", "-f", tracked.name)
    (repo / "sub").mkdir()
    assert "is tracked or staged in Git" in errors_of(full_root, override=repo / "sub" / ".." / tracked.name)


def test_the_check_only_reads_the_repository(full_root, repo):
    ovr = override_file(repo, OVR)
    index = repo / ".git" / "index"
    before = (index.read_bytes(), index.stat().st_mtime_ns, sorted(p.name for p in (repo / ".git").iterdir()))
    if os.geteuid() == 0:  # a checkout owned by another user, as in the container and CI
        subprocess.run(["chown", "-R", "12345", str(repo)], check=True)
    ok(full_root, override=ovr)
    assert (index.read_bytes(), index.stat().st_mtime_ns, sorted(p.name for p in (repo / ".git").iterdir())) == before


# ------------------------------------------------------------------ secrets
def _site_in(repo: Path, root: Path) -> Path:
    return site_file(repo, site_doc(root))


def test_untracked_secrets_file_is_accepted(full_root, repo):
    site = _site_in(repo, full_root)
    (site.parent / "test_site.secrets.yaml").write_text(f"console_passphrase: {SECRET}\n")
    res = ok(full_root, site=site)
    assert res.identity["status"]["site"]["secrets"] == "PRESENT"


@pytest.mark.parametrize("commit", [False, True])
def test_tracked_or_staged_secrets_file_is_refused(full_root, repo, commit):
    site = _site_in(repo, full_root)
    secrets = site.parent / "test_site.secrets.yaml"
    secrets.write_text(f"console_passphrase: {SECRET}\n")
    git(repo, "add", "-f", secrets.relative_to(repo).as_posix())
    if commit:
        git(repo, "commit", "-q", "-m", "tracked secrets")
    text = errors_of(full_root, site=site)
    assert "secrets file test_site.secrets.yaml is tracked or staged in Git" in text
    assert SECRET not in text and str(repo) not in text


def test_symlinked_secrets_file_pointing_into_the_index_is_refused(full_root, repo, tmp_path):
    tracked = repo / "elsewhere.secrets.yaml"
    tracked.write_text(f"console_passphrase: {SECRET}\n")
    git(repo, "add", "-f", tracked.name)
    site = site_file(tmp_path / "ext", site_doc(full_root))
    os.symlink(tracked, site.parent / "test_site.secrets.yaml")
    text = errors_of(full_root, site=site)
    assert "is tracked or staged in Git" in text and SECRET not in text


def test_secret_values_stay_out_of_outputs_identity_and_messages(full_root, repo, tmp_path, capsys):
    site = _site_in(repo, full_root)
    (site.parent / "test_site.secrets.yaml").write_text(f"console_passphrase: {SECRET}\n")
    res = ok(full_root, site=site)
    out = write_outputs(res, tmp_path / "rt")
    blob = json.dumps(res.identity) + "".join(res.warnings) + capsys.readouterr().out
    blob += "".join(f.read_text() for f in out.rglob("*") if f.is_file())
    assert SECRET not in blob
    assert hashlib.sha256(SECRET.encode()).hexdigest() not in blob
