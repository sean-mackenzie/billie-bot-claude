"""Launch-time resolution for ROS launch files (SW §26.4; V2-CFG-003, V2-CFG-005).

Use inside an OpaqueFunction so that resolution completes before any dependent node is created:

    def _setup(context):
        effective = resolve_for_launch(**{n: LaunchConfiguration(n).perform(context) for n in INPUT_OPTIONS})
        return [Node(..., parameters=parameter_files(effective, "my_node", [nominal_file]))]

The inputs, their environment defaults, explicit precedence and the explicit-absence value `none`
are those of the command line: both go through `resolver.select_inputs` (see the resolver's module
docstring). An empty launch argument means "not given".

A failed resolution, including an invalid input found before resolution starts, raises
ResolutionError after removing earlier generated outputs (where the resolver's output-directory
safety contract refuses removal, nothing is touched and the error says so); the launch then fails and
no node of that OpaqueFunction is started, and no node is ever given a directory that a successful
resolution did not return. Parameter files are ordered nominal first, then the generated overlays,
so the effective values win.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Iterable, Mapping

from . import identity
from .resolver import ABSENT, INPUT_OPTIONS, run

__all__ = ["ABSENT", "INPUT_OPTIONS", "parameter_files", "resolve_for_launch", "resolve_for_launch_with_snapshot"]


def resolve_for_launch(*, now: dt.datetime | None = None, env: Mapping[str, str] | None = None,
                       **options: str | Path | None) -> Path:
    """Resolve with the common input contract; returns the generated `effective` directory."""
    return resolve_for_launch_with_snapshot(now=now, env=env, **options)[0]


def resolve_for_launch_with_snapshot(*, now: dt.datetime | None = None, env: Mapping[str, str] | None = None,
                                     **options: str | Path | None) -> tuple[Path, str]:
    """As resolve_for_launch, and the snapshot identity (identity.snapshot_digest) of the resolution
    just made, computed from memory, not read back from the written files: a consumer given both can
    detect a snapshot modified or replaced after this resolution, its status included."""
    unknown = sorted(set(options) - set(INPUT_OPTIONS))
    if unknown:
        raise TypeError(f"unknown resolver inputs {unknown}; expected a subset of {INPUT_OPTIONS}")
    res, final = run(options, env, now)
    return final, identity.snapshot_digest(res.identity)


def parameter_files(effective_dir: Path, node_name: str, nominal_files: Iterable[str | Path] = ()) -> list[str]:
    effective_dir = Path(effective_dir)
    files = [str(f) for f in nominal_files] + [str(effective_dir / "ros" / "all_nodes.yaml")]
    node_file = effective_dir / "ros" / f"{node_name}.yaml"
    if node_file.exists():
        files.append(str(node_file))
    return files
