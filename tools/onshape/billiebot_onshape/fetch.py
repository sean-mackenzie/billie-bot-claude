"""Read-only data acquisition from Onshape with a local, git-ignored response cache.

Endpoints used (all GET, API v17, BasicAuth scope OAuth2Read; see the pipeline document for the
full table with parameters, schemas and unit conventions):

  version_info        /documents/d/{did}/versions/{vid}
  assembly_definition /assemblies/d/{did}/{wvm}/{wvmid}/e/{eid}
                      ?includeMateFeatures&includeMateConnectors&includeNonSolids
  assembly_mass       /assemblies/d/{did}/{wvm}/{wvmid}/e/{eid}/massproperties
  part_mass           /partstudios/d/{did}/{wvm}/{wvmid}/e/{eid}/massproperties
                      ?massAsGroup=false&useMassPropertyOverrides=true|false
  part_metadata       /metadata/d/{did}/{wvm}/{wvmid}/e/{eid}/p   (paginated via 'next')
  part_bbox           /parts/d/{did}/{wvm}/{wvmid}/e/{eid}/partid/{pid}/boundingboxes?includeHidden=true
  body_details        /parts/d/{did}/{wvm}/{wvmid}/e/{eid}/partid/{pid}/bodydetails
                      (coaxial-cylinder parts and the two chassis collision plates)
  partstudio_features /partstudios/d/{did}/{wvm}/{wvmid}/e/{eid}/features   (part-level connector names)

Immutable versions never change, so their cached responses are reused indefinitely; ``--refresh``
re-downloads. Workspace references are never cached.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .client import OnshapeClient
from .config import Config, first_rule
from .errors import MalformedResponseError, OfflineCacheMiss
from .urls import OnshapeRef

LOG = logging.getLogger("billiebot_onshape.fetch")


@dataclass(frozen=True)
class ElementRef:
    document_id: str
    wvm: str
    wvm_id: str
    element_id: str
    configuration: str = ""
    link_document_id: str | None = None

    def path(self, kind: str) -> str:
        return f"/{kind}/d/{self.document_id}/{self.wvm}/{self.wvm_id}/e/{self.element_id}"

    def params(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if self.configuration and self.configuration != "default":
            out["configuration"] = self.configuration
        if self.link_document_id:
            out["linkDocumentId"] = self.link_document_id
        return out

    @property
    def slug(self) -> str:
        cfg = hashlib.sha1(self.configuration.encode()).hexdigest()[:8] if self.configuration else "default"
        return f"{self.element_id}_{cfg}"


@dataclass(frozen=True)
class PartKey:
    document_id: str
    element_id: str
    part_id: str
    configuration: str = ""

    @property
    def slug(self) -> str:
        # Onshape part ids are case-sensitive ('RvHD' and 'RVHD' are different parts) but the
        # default macOS filesystem is case-insensitive, so the id is hex-encoded for file names.
        pid_hex = self.part_id.encode("utf-8").hex()
        cfg = hashlib.sha1(self.configuration.encode()).hexdigest()[:8] if self.configuration else "default"
        return f"{self.element_id}_{pid_hex}_{cfg}"


@dataclass
class FetchRecord:
    name: str
    path: str
    source: str  # "api" | "cache"
    fetched_at: str


@dataclass
class RawData:
    """Everything the extraction needs from Onshape, independent of how it was obtained."""

    ref: OnshapeRef
    version_info: dict[str, Any] | None = None
    assembly: dict[str, Any] | None = None
    assembly_mass: dict[str, Any] | None = None
    mass_override: dict[ElementRef, dict[str, Any]] = field(default_factory=dict)
    mass_plain: dict[ElementRef, dict[str, Any]] = field(default_factory=dict)
    metadata: dict[ElementRef, dict[str, Any]] = field(default_factory=dict)
    bbox: dict[PartKey, dict[str, Any]] = field(default_factory=dict)
    body_details: dict[PartKey, dict[str, Any]] = field(default_factory=dict)
    feature_names: dict[ElementRef, dict[str, str]] = field(default_factory=dict)
    records: list[FetchRecord] = field(default_factory=list)
    online: bool = False
    api_version: str = "v17"
    errors: list[str] = field(default_factory=list)

    def element_for_part(self, part: dict[str, Any]) -> ElementRef:
        return element_ref_for_part(self.ref, part)


def element_ref_for_part(asm_ref: OnshapeRef, part: dict[str, Any]) -> ElementRef:
    """Where a part referenced by the assembly lives, at the same immutable state as the assembly."""
    doc = part.get("documentId") or asm_ref.document_id
    cfg = part.get("configuration") or ""
    if doc == asm_ref.document_id:
        return ElementRef(doc, asm_ref.wvm, asm_ref.wvm_id, part["elementId"], cfg)
    if part.get("documentVersion"):
        return ElementRef(doc, "v", part["documentVersion"], part["elementId"], cfg, asm_ref.document_id)
    if part.get("documentMicroversion"):
        return ElementRef(doc, "m", part["documentMicroversion"], part["elementId"], cfg, asm_ref.document_id)
    raise MalformedResponseError(f"part {part.get('partId')!r} has no resolvable document state")


def part_key(part: dict[str, Any]) -> PartKey:
    return PartKey(part["documentId"], part["elementId"], part["partId"], part.get("configuration") or "")


class ResponseCache:
    def __init__(self, root: Path, ref: OnshapeRef, enabled: bool):
        self.dir = root / ref.cache_key
        self.enabled = enabled

    def _file(self, name: str) -> Path:
        return self.dir / f"{name}.json"

    def load(self, name: str) -> tuple[Any, str] | None:
        path = self._file(name)
        if not path.is_file():
            return None
        envelope = json.loads(path.read_text(encoding="utf-8"))
        return envelope["response"], envelope.get("fetched_at", "")

    def store(self, name: str, request_path: str, params: dict[str, Any] | None, response: Any, fetched_at: str) -> None:
        if not self.enabled:
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        envelope = {"request": {"path": request_path, "params": params or {}}, "fetched_at": fetched_at, "response": response}
        tmp = self._file(name).with_suffix(".tmp")
        tmp.write_text(json.dumps(envelope, indent=1, sort_keys=True), encoding="utf-8")
        tmp.replace(self._file(name))


class Fetcher:
    def __init__(self, config: Config, client: OnshapeClient | None, offline: bool = False, refresh: bool = False,
                 lenient_body_details: bool = False):
        self.config = config
        self.client = client
        self.offline = offline
        self.refresh = refresh
        # Comparison-only use of an older cache: body details requested by newer configuration
        # (e.g. plate cross-checks) may be absent; they are skipped instead of failing.
        self.lenient_body_details = lenient_body_details
        ref = config.ref
        self.cache = ResponseCache(config.path("cache_dir"), ref, enabled=ref.is_immutable)
        if not offline and client is None:
            raise ValueError("an OnshapeClient is required unless offline=True")

    def _get(self, raw: RawData, name: str, path: str, params: dict[str, Any] | None = None, paginated: bool = False) -> Any:
        if not self.refresh or self.offline:
            cached = self.cache.load(name) if (self.cache.enabled or self.offline) else None
            if cached is not None:
                response, fetched_at = cached
                raw.records.append(FetchRecord(name, path, "cache", fetched_at))
                return response
        if self.offline:
            raise OfflineCacheMiss(
                f"offline run, but '{name}' is not cached under {self.cache.dir}. Run once online "
                "(credentials configured) to populate the cache."
            )
        assert self.client is not None
        response = self.client.get_json_paginated(path, params) if paginated else self.client.get_json(path, params)
        fetched_at = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()
        self.cache.store(name, path, params, response, fetched_at)
        raw.records.append(FetchRecord(name, path, "api", fetched_at))
        raw.online = True
        return response

    # ------------------------------------------------------------------------------------------

    def fetch_assembly(self, raw: RawData | None = None) -> RawData:
        ref = self.config.ref
        raw = raw or RawData(ref=ref, api_version=self.config.assembly["onshape"].get("api_version", "v17"))
        req = self.config.request_settings
        if ref.wvm == "v":
            raw.version_info = self._get(raw, "version_info", f"/documents/d/{ref.document_id}/versions/{ref.wvm_id}")
        params = {
            "includeMateFeatures": str(bool(req.get("include_mate_features", True))).lower(),
            "includeMateConnectors": str(bool(req.get("include_mate_connectors", True))).lower(),
            "includeNonSolids": str(bool(req.get("include_non_solids", False))).lower(),
        }
        assembly = self._get(raw, "assembly_definition", ref.api_path("assemblies"), params)
        if not isinstance(assembly, dict) or "rootAssembly" not in assembly:
            raise MalformedResponseError("assembly definition response has no 'rootAssembly'")
        raw.assembly = assembly
        return raw

    def fetch_all(self) -> RawData:
        raw = self.fetch_assembly()
        ref = self.config.ref
        assert raw.assembly is not None
        overrides = str(bool(self.config.request_settings.get("use_mass_property_overrides", True))).lower()

        raw.assembly_mass = self._get(raw, "assembly_mass", ref.api_path("assemblies") + "/massproperties")

        parts = [p for p in raw.assembly.get("parts", []) if p.get("partId")]
        elements: dict[ElementRef, list[dict[str, Any]]] = {}
        for part in parts:
            elements.setdefault(element_ref_for_part(ref, part), []).append(part)

        for el in sorted(elements, key=lambda e: e.slug):
            base = el.params()
            raw.mass_override[el] = self._get(
                raw, f"part_mass_override_{el.slug}", el.path("partstudios") + "/massproperties",
                {**base, "massAsGroup": "false", "useMassPropertyOverrides": overrides},
            )
            raw.mass_plain[el] = self._get(
                raw, f"part_mass_plain_{el.slug}", el.path("partstudios") + "/massproperties",
                {**base, "massAsGroup": "false", "useMassPropertyOverrides": "false"},
            )
            raw.metadata[el] = self._get(raw, f"part_metadata_{el.slug}", el.path("metadata") + "/p", base, paginated=True)

        cylinder_parts = self._parts_needing_body_details(raw)
        for part in sorted(parts, key=lambda p: part_key(p).slug):
            key = part_key(part)
            el = element_ref_for_part(ref, part)
            part_path = el.path("parts") + f"/partid/{part['partId']}"
            raw.bbox[key] = self._get(raw, f"part_bbox_{key.slug}", part_path + "/boundingboxes", {**el.params(), "includeHidden": "true"})
            if key in cylinder_parts:
                try:
                    raw.body_details[key] = self._get(raw, f"body_details_{key.slug}", part_path + "/bodydetails", el.params())
                except OfflineCacheMiss:
                    if not self.lenient_body_details:
                        raise
                    raw.errors.append(f"body details for part {part['partId']} not cached (comparison run)")

        for part in parts:
            if part.get("mateConnectors"):
                el = element_ref_for_part(ref, part)
                if el not in raw.feature_names:
                    response = self._get(raw, f"partstudio_features_{el.slug}", el.path("partstudios") + "/features", el.params())
                    raw.feature_names[el] = feature_name_map(response)
        return raw

    def _parts_needing_body_details(self, raw: RawData) -> set[PartKey]:
        """Parts whose geometry method needs exact surfaces (e.g. wheel radius)."""
        from .assembly import AssemblyModel  # local import to avoid a cycle

        model = AssemblyModel.from_definition(raw.assembly or {})
        rules = self.config.components.get("geometry_methods") or []
        plates = ((self.config.components.get("collision") or {}).get("plates")) or []
        needed: set[PartKey] = set()
        for occ in model.part_occurrences():
            if first_rule(rules, occ.name_path, "method"):
                needed.add(occ.part_key)
            # Chassis plates: exact B-rep faces give an independent cross-check of the box extents.
            for plate in plates:
                sel = plate.get("select") or {}
                if sel.get("part_name") == occ.instance.base_name or (sel.get("part_id") and sel.get("part_id") == occ.instance.part_id):
                    needed.add(occ.part_key)
        return needed


def feature_name_map(features_response: Any) -> dict[str, str]:
    """featureId -> feature name from a Part Studio features response."""
    out: dict[str, str] = {}
    if not isinstance(features_response, dict):
        return out
    for feature in features_response.get("features") or []:
        message = feature.get("message", feature) if isinstance(feature, dict) else {}
        fid = message.get("featureId")
        name = message.get("name")
        if fid and name:
            out[str(fid)] = str(name)
    return out
