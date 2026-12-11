"""Launch-time resolution for ROS launch files (SW §26.4; V2-CFG-003, V2-CFG-005).

Use inside an OpaqueFunction so that resolution completes before any dependent node is created:

    def _setup(context):
        effective = resolve_for_launch(config_root=..., output_dir=..., host_role=...)
        return [Node(..., parameters=parameter_files(effective, "my_node", [nominal_file]))]

A failed resolution raises ResolutionError (after removing earlier outputs); the launch then fails
and no node of that OpaqueFunction is started. Parameter files are ordered nominal first, then the
generated overlays, so the effective values win.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Iterable

from .resolver import ResolverInputs, default_output_dir, find_config_root, resolve_and_write


def resolve_for_launch(*, config_root: str | Path | None = None, output_dir: str | Path | None = None,
                       host_role: str = "development", site: str | Path | None = None,
                       override: str | Path | None = None, now: dt.datetime | None = None) -> Path:
    out = Path(output_dir) if output_dir else default_output_dir()
    root = find_config_root(config_root)
    inp = ResolverInputs(root, host_role, override=Path(override) if override else None,
                         site=Path(site) if site else None, now=now)
    _, final = resolve_and_write(inp, out)
    return final


def parameter_files(effective_dir: Path, node_name: str, nominal_files: Iterable[str | Path] = ()) -> list[str]:
    effective_dir = Path(effective_dir)
    files = [str(f) for f in nominal_files] + [str(effective_dir / "ros" / "all_nodes.yaml")]
    node_file = effective_dir / "ros" / f"{node_name}.yaml"
    if node_file.exists():
        files.append(str(node_file))
    return files
