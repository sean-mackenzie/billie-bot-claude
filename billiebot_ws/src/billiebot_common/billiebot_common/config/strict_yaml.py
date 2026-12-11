"""YAML loading that refuses what the standard safe loader silently accepts (V2-CFG-009).

`yaml.safe_load` keeps the last of two equal keys in a mapping, so a parameter written twice is
silently resolved to one of its values. This loader makes a duplicate key an error that names the
key and both lines. Aliases and merge keys are also refused, so every value is written where it
is used.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class StrictYamlError(ValueError):
    pass


class _StrictLoader(yaml.SafeLoader):
    pass


def _construct_mapping(loader: _StrictLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    seen: dict[Any, int] = {}
    for key_node, _ in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            raise StrictYamlError(f"line {key_node.start_mark.line + 1}: merge keys (<<) are not allowed")
        key = loader.construct_object(key_node, deep=True)
        try:
            hash(key)
        except TypeError as exc:
            raise StrictYamlError(f"line {key_node.start_mark.line + 1}: unhashable key") from exc
        line = key_node.start_mark.line + 1
        if key in seen:
            raise StrictYamlError(f"duplicate key {key!r} at lines {seen[key]} and {line}")
        seen[key] = line
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


class _NoAliasComposer(_StrictLoader):
    def compose_node(self, parent, index):  # type: ignore[override]
        if self.check_event(yaml.AliasEvent):
            event = self.peek_event()
            raise StrictYamlError(f"line {event.start_mark.line + 1}: aliases are not allowed")
        return super().compose_node(parent, index)


def loads(text: str, where: str = "<string>") -> Any:
    try:
        return yaml.load(text, Loader=_NoAliasComposer)  # noqa: S506 - SafeLoader subclass
    except StrictYamlError as exc:
        raise StrictYamlError(f"{where}: {exc}") from None
    except yaml.YAMLError as exc:
        raise StrictYamlError(f"{where}: not valid YAML: {exc}") from None


def load(path: Path, where: str | None = None) -> Any:
    return loads(Path(path).read_text(encoding="utf-8"), where or str(path))
