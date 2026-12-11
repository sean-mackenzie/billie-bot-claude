"""Local-only input files: temporary overrides and site secrets (V2-CFG-006; V2-DAT-020; SW §26.5, §26.6).

A temporary override and a secrets file must stay local and untracked. A filename convention and a
`.gitignore` rule are not enough: an ignored name can still be added with `git add -f`, or be
tracked already. For a file that lies in a Git work tree this module therefore checks, separately:

  1. the filename convention (`*.calibration-override.yaml`, `*.secrets.yaml`);
  2. the ignore status (`git check-ignore`): the file must be ignored;
  3. the index status (`git ls-files --cached`): the file must be neither tracked nor staged.

Both the path as given (made absolute, symlinks kept) and its fully resolved target are checked, so
neither a symlink nor `..` segments can move a tracked file out of view. A file outside every Git
work tree is accepted: that is the supported external-directory mechanism (for example
`~/.config/billiebot/`). Inside the configuration root the filename convention applies even when
the root is not a Git checkout.

The checks only read: Git runs with optional locks disabled, file-system monitors off, and
`safe.directory` set for that one work tree, so that a read-only checkout or a checkout owned by
another user (the development container, CI) can be inspected without modifying it. When Git status
applies but cannot be established (Git missing, an unreadable repository, a path Git refuses), the
file is refused; it is never assumed to be untracked. File contents are never read here, and
messages name files by label, never by machine path.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

_GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR",
                 "GIT_CEILING_DIRECTORIES", "GIT_NAMESPACE")


class TrackingUnknown(RuntimeError):
    pass


def git_worktree_of(path: Path) -> Path | None:
    """The innermost directory above `path` that holds a `.git` entry (directory or file)."""
    for parent in Path(path).parents:
        if (parent / ".git").exists():
            return parent
    return None


def _git(top: Path, *args: str) -> int:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_DROP}
    env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"})
    cmd = ["git", "-c", f"safe.directory={top}", "-c", "core.fsmonitor=false", "-C", str(top), *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        raise TrackingUnknown(f"git could not be run ({type(exc).__name__})") from None
    return r.returncode


def tracking_status(path: Path, top: Path) -> tuple[bool, bool]:
    """(in_index, ignored) of `path` in the work tree `top`. Raises TrackingUnknown."""
    rel = Path(path).relative_to(top).as_posix()
    rc = _git(top, "ls-files", "--cached", "--error-unmatch", "--", rel)
    if rc not in (0, 1):
        raise TrackingUnknown("git ls-files failed")
    in_index = rc == 0
    rc = _git(top, "check-ignore", "-q", "--no-index", "--", rel)
    if rc not in (0, 1):
        raise TrackingUnknown("git check-ignore failed")
    return in_index, rc == 0


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def check_local_file(path: Path, *, suffix: str, label: str, what: str, config_root: Path | None = None) -> list[str]:
    """Errors (empty when acceptable) for a file that must be local and untracked."""
    given = Path(os.path.abspath(path))
    candidates = [given]
    try:
        resolved = Path(path).resolve(strict=False)
    except (OSError, RuntimeError):
        return [f"{what} {label}: its path cannot be resolved"]
    if resolved != given:
        candidates.append(resolved)
    roots = []
    if config_root is not None:
        roots = [Path(os.path.abspath(config_root)), Path(config_root).resolve()]
    errors: list[str] = []
    for c in candidates:
        named_ok = c.name.endswith(suffix)
        if not named_ok and any(_within(c, r) for r in roots):
            errors.append(f"{what} {label} lies in the configuration root and is not named *{suffix}; "
                          "it must be local and untracked (V2-CFG-006)")
            continue
        top = git_worktree_of(c)
        if top is None:
            continue
        if not named_ok:
            errors.append(f"{what} {label} lies in a Git work tree and is not named *{suffix}")
            continue
        try:
            in_index, ignored = tracking_status(c, top)
        except TrackingUnknown as exc:
            errors.append(f"{what} {label} lies in a Git work tree whose tracking status cannot be established "
                          f"({exc}); keep it outside the repository")
            continue
        if in_index:
            errors.append(f"{what} {label} is tracked or staged in Git; it must be local and untracked")
        elif not ignored:
            errors.append(f"{what} {label} is not ignored by Git; it must be local and untracked")
    return sorted(set(errors))
