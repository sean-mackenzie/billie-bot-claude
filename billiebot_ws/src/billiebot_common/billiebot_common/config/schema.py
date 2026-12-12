"""A small declarative schema checker for configuration documents (V2-CFG-009).

Schemas are YAML documents in the `schemas/` directory beside this module. Every mapping is closed: a key that the schema
does not name is an error. Numbers must be finite. A `quantity` is written `{value: <number>,
unit: <unit>}` and its unit must equal the schema's, so a value in the wrong unit is an error.

Node types:
  map        fields: {name: schema}; required: [names]; or `values: schema` for an id-keyed map
             (with optional `key_pattern`)
  list       items: schema; min_items; max_items
  string     non_empty; pattern; enum
  number     min; max; exclusive_min
  integer    min; max
  bool
  timestamp  ISO 8601 with a time zone (UTC recommended)
  quantity   unit; min; max; exclusive_min
  ipv4
  ref        name of an entry in the schema's `definitions`
Any node may carry `nullable: true` and `doc: <text>`.
"""

from __future__ import annotations

import datetime as dt
import ipaddress
import math
import re
from typing import Any

from .strict_yaml import load as _load_yaml


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_timestamp(v: Any) -> dt.datetime:
    if isinstance(v, dt.datetime):
        t = v
    elif isinstance(v, str):
        t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    else:
        raise ValueError(f"not a timestamp: {v!r}")
    if t.tzinfo is None:
        raise ValueError(f"timestamp {v!r} has no timezone (use UTC, e.g. 2027-01-01T12:00:00Z)")
    return t.astimezone(dt.timezone.utc)


class Schema:
    def __init__(self, doc: dict[str, Any], name: str):
        self.doc = doc
        self.name = name
        self.definitions = doc.get("definitions", {})

    @classmethod
    def load(cls, path) -> "Schema":
        doc = _load_yaml(path)
        return cls(doc, doc.get("schema_id", str(path)))

    def validate(self, data: Any) -> list[str]:
        errors: list[str] = []
        self._check(self.doc["root"], data, "", errors)
        return errors

    # ------------------------------------------------------------------------------ internals
    def _check(self, node: dict, v: Any, where: str, errors: list[str]) -> None:
        here = where or "<root>"
        if node.get("type") == "ref":
            nullable = node.get("nullable", False)
            node = self.definitions[node["name"]]
            if nullable and not node.get("nullable"):
                node = {**node, "nullable": True}
        if v is None:
            if not node.get("nullable"):
                errors.append(f"{here}: a value is required (null given)")
            return
        t = node["type"]
        if t == "map":
            if not isinstance(v, dict):
                errors.append(f"{here}: expected a mapping, got {type(v).__name__}")
                return
            if "values" in node:
                pat = node.get("key_pattern")
                for k, sub in v.items():
                    if not isinstance(k, str) or (pat and not re.fullmatch(pat, k)):
                        errors.append(f"{here}: key {k!r} is not a valid identifier")
                        continue
                    self._check(node["values"], sub, f"{where}.{k}" if where else k, errors)
                return
            fields = node.get("fields", {})
            for k in v:
                if k not in fields:
                    errors.append(f"{here}: unknown key {k!r}")
            for k in node.get("required", []):
                if k not in v:
                    errors.append(f"{here}: missing required key {k!r}")
            for k, sub in fields.items():
                if k in v:
                    self._check(sub, v[k], f"{where}.{k}" if where else k, errors)
        elif t == "list":
            if not isinstance(v, list):
                errors.append(f"{here}: expected a list, got {type(v).__name__}")
                return
            if len(v) < node.get("min_items", 0):
                errors.append(f"{here}: needs at least {node['min_items']} items, got {len(v)}")
            if "max_items" in node and len(v) > node["max_items"]:
                errors.append(f"{here}: allows at most {node['max_items']} items, got {len(v)}")
            for i, item in enumerate(v):
                self._check(node["items"], item, f"{here}[{i}]", errors)
        elif t == "string":
            if not isinstance(v, str):
                errors.append(f"{here}: expected a string, got {v!r}")
                return
            if node.get("non_empty") and not v.strip():
                errors.append(f"{here}: must not be empty")
            if "enum" in node and v not in node["enum"]:
                errors.append(f"{here}: {v!r} is not one of {node['enum']}")
            if "pattern" in node and not re.fullmatch(node["pattern"], v):
                errors.append(f"{here}: {v!r} does not match {node['pattern']}")
        elif t in ("number", "integer"):
            if t == "integer" and not (isinstance(v, int) and not isinstance(v, bool)):
                errors.append(f"{here}: expected an integer, got {v!r}")
                return
            if not _is_number(v) or not math.isfinite(v):
                errors.append(f"{here}: expected a finite number, got {v!r}")
                return
            self._bounds(node, v, here, errors)
        elif t == "quantity":
            if not isinstance(v, dict) or set(v) != {"value", "unit"}:
                errors.append(f"{here}: expected {{value: <number>, unit: {node['unit']!r}}}, got {v!r}")
                return
            if v["unit"] != node["unit"]:
                errors.append(f"{here}: unit {v['unit']!r} is wrong; expected {node['unit']!r}")
                return
            if not _is_number(v["value"]) or not math.isfinite(v["value"]):
                errors.append(f"{here}: expected a finite number, got {v['value']!r}")
                return
            self._bounds(node, v["value"], here, errors)
        elif t == "bool":
            if not isinstance(v, bool):
                errors.append(f"{here}: expected true or false, got {v!r}")
        elif t == "timestamp":
            try:
                parse_timestamp(v)
            except ValueError as exc:
                errors.append(f"{here}: {exc}")
        elif t == "ipv4":
            try:
                ipaddress.IPv4Address(v)
            except (ipaddress.AddressValueError, ValueError):
                errors.append(f"{here}: {v!r} is not an IPv4 address")
        else:
            errors.append(f"{here}: schema error: unknown type {t!r}")

    @staticmethod
    def _bounds(node: dict, x: float, here: str, errors: list[str]) -> None:
        if "min" in node and x < node["min"]:
            errors.append(f"{here}: {x} is below the minimum {node['min']}")
        if "exclusive_min" in node and x <= node["exclusive_min"]:
            errors.append(f"{here}: {x} must be greater than {node['exclusive_min']}")
        if "max" in node and x > node["max"]:
            errors.append(f"{here}: {x} is above the maximum {node['max']}")
