"""Parsing of the Onshape assembly definition into occurrences, mate connectors and mates.

Verified against the live API (v17) and the OpenAPI schema ``BTAssemblyDefinitionInfo``:

* ``rootAssembly.occurrences[].transform`` holds 16 numbers: a row-major 4x4 matrix mapping the
  occurrence's own (Part Studio / sub-assembly) coordinates into ROOT assembly coordinates, in
  metres. Nested occurrences (paths of length > 1) are already expressed relative to the root, not
  to their parent sub-assembly.
* Assembly-level mate connectors (``features[]`` with featureType 'mateConnector') carry
  ``featureData.occurrence`` (path of instance ids, [] = the assembly origin) and
  ``featureData.mateConnectorCS`` {origin, xAxis, yAxis, zAxis} expressed in that owning
  occurrence's coordinates. The global pose is therefore T_G_owner @ T_owner_connector.
* Connectors defined inside a sub-assembly use paths relative to that sub-assembly. Every
  occurrence of the sub-assembly yields one resolved connector (repeated instances are kept
  distinct by owner path).
* Part Studio mate connectors appear under ``parts[].mateConnectors`` (featureId + CS in part
  coordinates); their names come from the Part Studio features endpoint.

An unresolved owner occurrence is an error for that connector; it is never treated as identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .fetch import PartKey
from .transforms import TransformError, from_axes, validate_transform

ROOT: tuple[str, ...] = ()


@dataclass(frozen=True)
class Instance:
    id: str
    name: str
    type: str
    part_id: str | None
    element_id: str | None
    document_id: str | None
    configuration: str
    suppressed: bool
    is_standard_content: bool

    @property
    def base_name(self) -> str:
        """Instance name without the ' <n>' suffix."""
        name = self.name
        if name.endswith(">") and " <" in name:
            return name.rsplit(" <", 1)[0]
        return name


@dataclass
class Occurrence:
    path: tuple[str, ...]
    T: np.ndarray | None
    hidden: bool
    fixed: bool
    instance: Instance
    names: tuple[str, ...]
    error: str | None = None

    @property
    def name_path(self) -> str:
        return "/".join(self.names)

    @property
    def is_part(self) -> bool:
        return self.instance.type == "Part" and bool(self.instance.part_id)

    @property
    def part_key(self) -> PartKey:
        inst = self.instance
        return PartKey(inst.document_id or "", inst.element_id or "", inst.part_id or "", inst.configuration or "")


@dataclass
class ConnectorRecord:
    name: str
    feature_id: str
    scope: str  # 'root' | 'subassembly' | 'part'
    owner_path: tuple[str, ...]
    owner_names: tuple[str, ...]
    T_owner: np.ndarray | None
    suppressed: bool
    T_global: np.ndarray | None = None
    error: str | None = None
    defined_in: str = ""  # human-readable definition scope

    @property
    def owner_label(self) -> str:
        return "/".join(self.owner_names) if self.owner_names else "(assembly origin)"


@dataclass
class MateEntity:
    occurrence: tuple[str, ...]
    T_cs: np.ndarray | None


@dataclass
class Mate:
    name: str
    feature_id: str
    mate_type: str
    entities: list[MateEntity]
    suppressed: bool
    scope_path: tuple[str, ...]


@dataclass
class AssemblyModel:
    definition: dict[str, Any]
    instances: dict[tuple[str, ...], Instance] = field(default_factory=dict)
    occurrences: dict[tuple[str, ...], Occurrence] = field(default_factory=dict)
    connectors: list[ConnectorRecord] = field(default_factory=list)
    mates: list[Mate] = field(default_factory=list)
    groups: list[list[tuple[str, ...]]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    rigid_set: set[tuple[str, ...]] = field(default_factory=set)
    dof_mates_by_occurrence: dict[tuple[str, ...], list[str]] = field(default_factory=dict)

    # ------------------------------------------------------------------------------------------
    @classmethod
    def from_definition(cls, definition: dict[str, Any], part_connector_names: dict[tuple[str, str, str], dict[str, str]] | None = None) -> "AssemblyModel":
        model = cls(definition=definition)
        root = definition.get("rootAssembly") or {}
        subdefs: dict[tuple[str, str, str], dict[str, Any]] = {}
        for sub in definition.get("subAssemblies") or []:
            subdefs[(sub.get("documentId", ""), sub.get("elementId", ""), sub.get("configuration", "") or "")] = sub

        def sub_for(inst: Instance) -> dict[str, Any] | None:
            return subdefs.get((inst.document_id or "", inst.element_id or "", inst.configuration or ""))

        def make_instance(raw: dict[str, Any]) -> Instance:
            return Instance(
                id=str(raw.get("id")),
                name=str(raw.get("name", raw.get("id"))),
                type=str(raw.get("type", "")),
                part_id=raw.get("partId"),
                element_id=raw.get("elementId"),
                document_id=raw.get("documentId"),
                configuration=raw.get("configuration", "") or "",
                suppressed=bool(raw.get("suppressed", False)),
                is_standard_content=bool(raw.get("isStandardContent", False)),
            )

        # Instance lookup for every path depth (walk sub-assembly definitions).
        def register(prefix: tuple[str, ...], instance_list: list[dict[str, Any]], depth: int) -> None:
            if depth > 32:
                model.problems.append("sub-assembly nesting deeper than 32 levels; aborting walk")
                return
            for raw_inst in instance_list or []:
                inst = make_instance(raw_inst)
                path = prefix + (inst.id,)
                model.instances[path] = inst
                if inst.type == "Assembly":
                    sub = sub_for(inst)
                    if sub is None:
                        model.problems.append(f"sub-assembly definition for instance {inst.name!r} not found")
                    else:
                        register(path, sub.get("instances") or [], depth + 1)

        register(ROOT, root.get("instances") or [], 0)

        for raw_occ in root.get("occurrences") or []:
            path = tuple(raw_occ.get("path") or [])
            inst = model.instances.get(path)
            if inst is None:
                model.problems.append(f"occurrence path {list(path)} does not match any instance")
                continue
            names = tuple(model.instances[path[: i + 1]].name for i in range(len(path)))
            T, error = None, None
            try:
                T = validate_transform(raw_occ.get("transform"))
            except TransformError as exc:
                error = f"invalid occurrence transform: {exc}"
            model.occurrences[path] = Occurrence(
                path=path, T=T, hidden=bool(raw_occ.get("hidden", False)), fixed=bool(raw_occ.get("fixed", False)),
                instance=inst, names=names, error=error,
            )

        # Mate connectors and mates: root assembly, then every occurrence of every sub-assembly.
        model._collect_features(root.get("features") or [], ROOT, "root assembly")
        for path, inst in sorted(model.instances.items()):
            if inst.type == "Assembly" and path in model.occurrences:
                sub = sub_for(inst)
                if sub is not None:
                    model._collect_features(sub.get("features") or [], path, f"sub-assembly {inst.name!r}")

        # Part Studio (part-level) mate connectors.
        names_lookup = part_connector_names or {}
        for part in definition.get("parts") or []:
            for mc in part.get("mateConnectors") or []:
                fid = str(mc.get("featureId", ""))
                key = (part.get("documentId", ""), part.get("elementId", ""), part.get("configuration", "") or "")
                name = (names_lookup.get(key) or {}).get(fid)
                for occ in model.part_occurrences():
                    inst = occ.instance
                    if (inst.document_id, inst.element_id, inst.part_id, inst.configuration or "") != (
                        part.get("documentId"), part.get("elementId"), part.get("partId"), part.get("configuration", "") or ""
                    ):
                        continue
                    rec = model._connector_from_cs(
                        name or f"<unnamed part connector {fid}>", fid, "part", occ.path, mc.get("mateConnectorCS"), False,
                        f"part studio of {inst.base_name!r}",
                    )
                    if name is None:
                        rec.error = (rec.error or "") + " name unresolved (Part Studio features lookup unavailable)"
                    model.connectors.append(rec)

        model._resolve_globals()
        model._analyse_rigidity(definition)
        return model

    # ------------------------------------------------------------------------------------------
    def _connector_from_cs(self, name: str, fid: str, scope: str, owner: tuple[str, ...], cs: Any, suppressed: bool, defined_in: str) -> ConnectorRecord:
        owner_names = tuple(self.instances[owner[: i + 1]].name for i in range(len(owner))) if all(
            owner[: i + 1] in self.instances for i in range(len(owner))
        ) else tuple(owner)
        rec = ConnectorRecord(name=name, feature_id=fid, scope=scope, owner_path=owner, owner_names=owner_names,
                              T_owner=None, suppressed=suppressed, defined_in=defined_in)
        try:
            rec.T_owner = cs_to_matrix(cs)
        except (TransformError, KeyError, TypeError, ValueError) as exc:
            rec.error = f"invalid mateConnectorCS: {exc}"
        return rec

    def _collect_features(self, features: list[dict[str, Any]], scope_path: tuple[str, ...], defined_in: str) -> None:
        for feature in features:
            ftype = feature.get("featureType")
            data = feature.get("featureData") or {}
            fid = str(feature.get("id", ""))
            suppressed = bool(feature.get("suppressed", False))
            if ftype == "mateConnector":
                owner = scope_path + tuple(data.get("occurrence") or [])
                scope = "root" if scope_path == ROOT else "subassembly"
                self.connectors.append(self._connector_from_cs(
                    str(data.get("name", fid)), fid, scope, owner, data.get("mateConnectorCS"), suppressed, defined_in,
                ))
            elif ftype == "mate":
                entities = []
                for ent in data.get("matedEntities") or []:
                    T_cs = None
                    try:
                        T_cs = cs_to_matrix(ent.get("matedCS") or ent.get("mateConnectorCS"))
                    except (TransformError, KeyError, TypeError, ValueError):
                        pass
                    entities.append(MateEntity(scope_path + tuple(ent.get("matedOccurrence") or []), T_cs))
                self.mates.append(Mate(str(data.get("name", fid)), fid, str(data.get("mateType", "")), entities, suppressed, scope_path))
            elif ftype == "mateGroup":
                members = [scope_path + tuple(o.get("occurrence") or o) if isinstance(o, dict) else scope_path + tuple(o)
                           for o in data.get("occurrences") or []]
                if not suppressed and members:
                    self.groups.append(members)

    def _resolve_globals(self) -> None:
        for rec in self.connectors:
            if rec.T_owner is None:
                continue
            if rec.owner_path == ROOT:
                rec.T_global = rec.T_owner.copy()
                continue
            occ = self.occurrences.get(rec.owner_path)
            if occ is None:
                rec.error = f"owner occurrence {list(rec.owner_path)} not found in assembly occurrences (unresolved ownership)"
            elif occ.T is None:
                rec.error = f"owner occurrence {occ.name_path!r} has an invalid transform ({occ.error})"
            else:
                rec.T_global = occ.T @ rec.T_owner

    def _analyse_rigidity(self, definition: dict[str, Any]) -> None:
        """Union-find over FASTENED mates, mate groups, fixed occurrences and rigid sub-assemblies.

        ``rigid_set`` is the set of occurrence paths rigidly connected to the assembly origin.
        Anything else can move relative to base_link in the CAD model (wheels, hubs, casters).
        """
        parent: dict[tuple[str, ...], tuple[str, ...]] = {ROOT: ROOT}
        for path in self.occurrences:
            parent[path] = path

        def find(x: tuple[str, ...]) -> tuple[str, ...]:
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a: tuple[str, ...], b: tuple[str, ...]) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for path, occ in self.occurrences.items():
            if occ.fixed:
                union(ROOT, path)
        for mate in self.mates:
            if mate.suppressed or len(mate.entities) < 2:
                continue
            if mate.mate_type == "FASTENED":
                union(mate.entities[0].occurrence, mate.entities[1].occurrence)
            else:
                for ent in mate.entities:
                    self.dof_mates_by_occurrence.setdefault(ent.occurrence, []).append(f"{mate.name} ({mate.mate_type})")
        for members in self.groups:
            for other in members[1:]:
                union(members[0], other)
        subdefs = {(s.get("documentId", ""), s.get("elementId", ""), s.get("configuration", "") or ""): s
                   for s in definition.get("subAssemblies") or []}
        for path, inst in self.instances.items():
            if inst.type != "Assembly":
                continue
            sub = subdefs.get((inst.document_id or "", inst.element_id or "", inst.configuration or ""))
            if sub and sub.get("isRigid"):
                for other in self.occurrences:
                    if other[: len(path)] == path:
                        union(path, other)
        root = find(ROOT)
        self.rigid_set = {p for p in parent if find(p) == root}

    # ------------------------------------------------------------------------------------------
    def part_occurrences(self) -> list[Occurrence]:
        return [o for p, o in sorted(self.occurrences.items()) if o.is_part and not self._suppressed(p)]

    def _suppressed(self, path: tuple[str, ...]) -> bool:
        return any(self.instances.get(path[: i + 1]) and self.instances[path[: i + 1]].suppressed for i in range(len(path)))

    def is_rigid(self, path: tuple[str, ...]) -> bool:
        return path in self.rigid_set

    def connectors_named(self, name: str) -> list[ConnectorRecord]:
        return [c for c in self.connectors if c.name == name]

    def mates_for(self, path: tuple[str, ...]) -> list[Mate]:
        return [m for m in self.mates if any(e.occurrence == path for e in m.entities)]


def cs_to_matrix(cs: Any) -> np.ndarray:
    if not isinstance(cs, dict):
        raise TransformError("coordinate system missing")
    return from_axes(cs["origin"], cs["xAxis"], cs.get("yAxis"), cs["zAxis"])
