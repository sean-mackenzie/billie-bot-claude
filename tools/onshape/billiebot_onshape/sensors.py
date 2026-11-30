"""Sensor intrinsic / operational parameter catalog (repository-sourced, not CAD-sourced)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .existing import _yaml_key_line

STATUS_BY_SCOPE = {
    "operational": "defined",
    "node_default": "defined (node default)",
    "firmware": "defined (firmware)",
    "simulation": "simulation_only",
    "bench_test": "bench_test_only",
    "comment_only": "comment_only",
    "cad_nominal": "cad_nominal",
    "undefined": "undefined",
}


@dataclass
class SensorParamRow:
    component: str
    parameter: str
    value: Any
    unit: str
    source: str
    scope: str
    status: str
    notes: str


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def build_sensor_catalog(repo_root: Path, sensors_cfg: dict[str, Any], cad_quantities: dict[str, float | int | None]) -> list[SensorParamRow]:
    rows: list[SensorParamRow] = []
    cache: dict[str, str] = {}

    def read(rel: str) -> str | None:
        if rel not in cache:
            path = repo_root / rel
            cache[rel] = path.read_text(encoding="utf-8") if path.is_file() else ""
        return cache[rel] or None

    for entry in sensors_cfg.get("parameters") or []:
        kind = entry.get("kind")
        scope = entry.get("scope", "undefined")
        value: Any = None
        source = ""
        status = STATUS_BY_SCOPE.get(scope, scope)
        notes = str(entry.get("notes", "") or "")
        rel = entry.get("file")
        if kind == "yaml_key":
            text = read(rel)
            if text is None:
                status = "not_found (file missing)"
            else:
                data: Any = yaml.safe_load(text)
                for part in str(entry["key"]).split("."):
                    data = data.get(part) if isinstance(data, dict) else None
                if data is None:
                    status = "not_found"
                else:
                    value = data
                source = f"{rel}:{_yaml_key_line(text, entry['key']) or ''}".rstrip(":")
        elif kind == "python_default":
            text = read(rel)
            match = re.search(rf"declare_parameter\(\s*['\"]{re.escape(entry['param'])}['\"]\s*,\s*([^)]+)\)", text or "")
            if match:
                value = match.group(1).strip().strip("'\"")
                source = f"{rel}:{_line(text, match.start())}"
            else:
                status = "not_found"
                source = rel or ""
        elif kind == "regex":
            text = read(rel)
            match = re.search(entry["pattern"], text or "")
            if match:
                value = match.group(1).strip()
                source = f"{rel}:{_line(text, match.start(1))}"
            else:
                status = "not_found"
                source = rel or ""
        elif kind == "cad":
            value = cad_quantities.get(entry.get("quantity", ""))
            source = "Onshape CAD (this extraction)"
            if value is None:
                status = "not_available"
        else:  # undefined
            source = ""
        rows.append(SensorParamRow(
            component=str(entry.get("component", "")), parameter=str(entry.get("parameter", "")),
            value=value, unit=str(entry.get("unit", "") or ""), source=source, scope=scope, status=status, notes=notes,
        ))
    return rows
