"""Build stamp: the repository state a host's software was BUILT from (SW §30.5; V2-DEP-004, -005).

`capture(source_dir)` runs at build time only (the package's setup.py `build_py` step) and writes
`_build_stamp.json` into the BUILT package, never into the source tree. At run time `load()` reads
that file and nothing else: a checkout present on the host when a node starts (possibly at another
commit, or modified since) never replaces the build identity. An installation without a stamp
(a symlink or `develop` install, or a build where git was unavailable) has no established build
identity, and says so.

Every outcome is explicit; nothing is guessed:

  repository_commit   the commit HEAD resolved to (`git rev-parse --verify HEAD^{commit}`), with
                      `detached` (no branch checked out, normal in CI) and `shallow` recorded
  repository_tag      the tags pointing exactly at that commit; `untagged` only when the clone is
                      complete (in a shallow clone tags may simply not have been fetched, so
                      absence of a tag is not established)
  source_tree_state   `clean` or `modified` from `git status --porcelain` (tracked changes AND
                      untracked, not-ignored files count as modified: they can enter a build)
  not established     git missing, not a repository, unborn HEAD, git errors, or inconsistent
                      metadata (for example a HEAD that git status and rev-parse disagree on)

At run time a stamp is used only when it is well formed (`problems()` empty): a known format and
time, a 40-hex commit, tag names, `clean` or `modified`, statuses consistent with each other (no tag
or tree state established without a commit, `UNTAGGED` only in a complete clone) and no value on an
element that is not established. A malformed stamp is treated like a missing one: the build identity
is NOT_ESTABLISHED and the reason is reported.

Commands run with `-c safe.directory=<the repository top found by walking up for .git>` (the
container builds a checkout owned by another user) and with a minimal environment, so that a
caller's GIT_DIR or GIT_WORK_TREE cannot redirect them. Nothing written here is secret: commit,
tag names, a count of modified paths, the git version.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

FORMAT = "billiebot.build_stamp/1"
STAMP_FILE = "_build_stamp.json"
ESTABLISHED, NOT_ESTABLISHED, UNTAGGED = "ESTABLISHED", "NOT_ESTABLISHED", "UNTAGGED"
KEYS = ("repository_commit", "repository_tag", "source_tree_state")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
TAG_RE = re.compile(r"^[^\s,~^:?*\[\\]+$")  # one tag name: no whitespace, separator or ref-forbidden character
TREE_STATES = ("clean", "modified")


def find_repository_top(start: Path) -> Path | None:
    for p in [start, *start.parents]:
        if (p / ".git").exists():
            return p
    return None


class _Git:
    def __init__(self, top: Path, git: str = "git"):
        self.top, self.git = top, git

    def __call__(self, *args: str) -> tuple[int, str]:
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
               "HOME": os.environ.get("HOME", "/nonexistent"), "GIT_OPTIONAL_LOCKS": "0"}
        p = subprocess.run([self.git, "-c", f"safe.directory={self.top}", "-C", str(self.top), *args],
                           capture_output=True, text=True, env=env, timeout=60, check=False)
        return p.returncode, p.stdout.strip() if p.returncode == 0 else p.stderr.strip()


def _element(status: str, value: str = "", detail: str = "") -> dict[str, str]:
    return {"status": status, "value": value, "detail": detail}


def capture(source_dir: Path, *, git: str = "git", now: dt.datetime | None = None) -> dict[str, Any]:
    """The build stamp of the repository containing source_dir (never raises for repository states)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    stamp: dict[str, Any] = {"format": FORMAT, "stamped_at": now.isoformat(), "git_version": None,
                             "detached": None, "shallow": None}
    missing = _element(NOT_ESTABLISHED)

    def fail(reason: str) -> dict[str, Any]:
        for k in ("repository_commit", "repository_tag", "source_tree_state"):
            stamp[k] = {**missing, "detail": reason}
        return stamp

    top = find_repository_top(Path(source_dir).resolve())
    if top is None:
        return fail("not built from a git repository (no .git above the package source)")
    run = _Git(top, git)
    try:
        rc, out = run("--version")
    except FileNotFoundError:
        return fail("git is not available at build time")
    except (OSError, subprocess.SubprocessError) as exc:
        return fail(f"git could not be run: {type(exc).__name__}")
    stamp["git_version"] = out if rc == 0 else None
    rc, commit = run("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    if rc != 0 or len(commit) != 40:
        return fail("HEAD does not resolve to a commit (unborn branch or damaged repository)")
    rc_sh, shallow = run("rev-parse", "--is-shallow-repository")
    rc_sym, _ = run("symbolic-ref", "-q", "HEAD")
    stamp["detached"] = rc_sym != 0
    stamp["shallow"] = shallow == "true" if rc_sh == 0 else None
    notes = []
    if stamp["detached"]:
        notes.append("detached HEAD")
    if stamp["shallow"]:
        notes.append("shallow clone")
    stamp["repository_commit"] = _element(ESTABLISHED, commit, "; ".join(notes))

    rc_t, tags = run("tag", "--points-at", commit)
    if rc_t != 0:
        stamp["repository_tag"] = _element(NOT_ESTABLISHED, detail="git tag failed")
    elif tags:
        stamp["repository_tag"] = _element(ESTABLISHED, ",".join(sorted(tags.split())))
    elif stamp["shallow"] is not False:
        stamp["repository_tag"] = _element(NOT_ESTABLISHED, detail="no tag found, but the clone is shallow "
                                                                   "(or its depth unknown): tags may be missing")
    else:
        stamp["repository_tag"] = _element("UNTAGGED", detail="no tag points at the build commit")

    rc_s, status = run("status", "--porcelain=v1", "--untracked-files=normal")
    rc_h, head_again = run("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    if rc_s != 0:
        stamp["source_tree_state"] = _element(NOT_ESTABLISHED, detail="git status failed")
    elif rc_h != 0 or head_again != commit:
        return fail("inconsistent repository metadata: HEAD changed while the stamp was taken")
    else:
        n = len([ln for ln in status.splitlines() if ln.strip()])
        stamp["source_tree_state"] = (_element(ESTABLISHED, "clean") if n == 0 else
                                      _element(ESTABLISHED, "modified", f"{n} modified or untracked path(s)"))
    return stamp


def write(stamp: dict[str, Any], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(stamp, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def problems(doc: Any) -> list[str]:
    """Why `doc` is not a well-formed build stamp (empty when it is)."""
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        return ["not a build stamp of format " + FORMAT]
    out = []
    try:
        dt.datetime.fromisoformat(doc["stamped_at"])
    except (KeyError, TypeError, ValueError):
        out.append("stamped_at missing or not an ISO 8601 time")
    for k in ("detached", "shallow"):
        if doc.get(k) not in (True, False, None):
            out.append(f"{k} must be true, false or null")
    if not isinstance(doc.get("git_version"), (str, type(None))):
        out.append("git_version must be text or null")
    el = {}
    for k in KEYS:
        e = doc.get(k)
        if (not isinstance(e, dict) or not isinstance(e.get("status"), str) or not isinstance(e.get("value"), str)
                or not isinstance(e.get("detail", ""), str)):
            out.append(f"{k} missing or malformed")
            continue
        el[k] = e
    if out:
        return out
    commit, tag, tree = (el[k] for k in KEYS)
    for k, e, allowed in (("repository_commit", commit, (ESTABLISHED, NOT_ESTABLISHED)),
                          ("repository_tag", tag, (ESTABLISHED, NOT_ESTABLISHED, UNTAGGED)),
                          ("source_tree_state", tree, (ESTABLISHED, NOT_ESTABLISHED))):
        if e["status"] not in allowed:
            out.append(f"{k}: unknown status {e['status']!r}")
        elif e["status"] != ESTABLISHED and e["value"]:
            out.append(f"{k}: a value on an element that is not established")
    if out:
        return out
    if commit["status"] == ESTABLISHED and not COMMIT_RE.match(commit["value"]):
        out.append("repository_commit: not a 40-character lower-case hexadecimal commit")
    if tag["status"] == ESTABLISHED and not all(TAG_RE.match(t) for t in tag["value"].split(",")):
        out.append("repository_tag: not a list of tag names")
    if tree["status"] == ESTABLISHED and tree["value"] not in TREE_STATES:
        out.append(f"source_tree_state: must be one of {TREE_STATES}")
    if commit["status"] != ESTABLISHED and (tag["status"] != NOT_ESTABLISHED or tree["status"] != NOT_ESTABLISHED):
        out.append("a tag or tree state is established without an established commit")
    if tag["status"] == UNTAGGED and doc.get("shallow") is not False:
        out.append("repository_tag: untagged is only known in a complete (not shallow) clone")
    return out


def load(path: Path | None = None, errors: list[str] | None = None) -> dict[str, Any] | None:
    """The stamp of this installation, or None when there is none or it is malformed (the reasons are
    appended to `errors` when given)."""
    p = Path(path) if path else Path(__file__).with_name(STAMP_FILE)
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        if errors is not None:
            errors.append(f"build stamp unreadable ({type(exc).__name__})")
        return None
    bad = problems(doc)
    if bad:
        if errors is not None:
            errors.extend(bad)
        return None
    return doc
