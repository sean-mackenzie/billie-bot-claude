"""Parsing of Onshape document URLs and host allowlisting."""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from .errors import ConfigError, UntrustedHostError

_ID = r"[0-9a-f]{24}"
_URL_PATH = re.compile(
    rf"^/documents/(?P<did>{_ID})/(?P<wvm>[wvm])/(?P<wvmid>{_ID})/e/(?P<eid>{_ID})/?$"
)
_ID_RE = re.compile(rf"^{_ID}$")


@dataclass(frozen=True)
class OnshapeRef:
    """A document/element reference. ``wvm`` is 'v' (immutable version), 'w' or 'm'."""

    base_url: str
    document_id: str
    wvm: str
    wvm_id: str
    element_id: str

    @property
    def is_immutable(self) -> bool:
        return self.wvm in ("v", "m")

    @property
    def url(self) -> str:
        return (
            f"{self.base_url}/documents/{self.document_id}/{self.wvm}/{self.wvm_id}"
            f"/e/{self.element_id}"
        )

    @property
    def cache_key(self) -> str:
        return f"{self.document_id}_{self.wvm}_{self.wvm_id}_{self.element_id}"

    def api_path(self, kind: str) -> str:
        """Element-scoped API path, e.g. kind='assemblies'."""
        return f"/{kind}/d/{self.document_id}/{self.wvm}/{self.wvm_id}/e/{self.element_id}"


def normalize_base_url(base_url: str) -> str:
    parsed = urlparse(base_url.strip())
    if parsed.scheme != "https":
        raise UntrustedHostError(f"Onshape base URL must use https (got scheme {parsed.scheme!r})")
    if not parsed.hostname:
        raise UntrustedHostError("Onshape base URL has no host")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.username:
        raise UntrustedHostError("Onshape base URL must be scheme://host only (no path, query or user info)")
    port = f":{parsed.port}" if parsed.port else ""
    return f"https://{parsed.hostname.lower()}{port}"


def host_allowed(host: str | None, allowed_hosts: list[str] | tuple[str, ...]) -> bool:
    """Exact or wildcard ('*.onshape.com') match, case-insensitive."""
    if not host:
        return False
    host = host.lower()
    return any(fnmatch.fnmatchcase(host, pattern.lower()) for pattern in allowed_hosts)


def check_base_url(base_url: str, allowed_hosts: list[str] | tuple[str, ...]) -> str:
    normalized = normalize_base_url(base_url)
    host = urlparse(normalized).hostname
    if not host_allowed(host, allowed_hosts):
        raise UntrustedHostError(
            f"Onshape host {host!r} is not in the configured allowlist {list(allowed_hosts)}; "
            "refusing to send credentials to it"
        )
    return normalized


def parse_document_url(url: str) -> OnshapeRef:
    """Parse https://<host>/documents/<did>/<w|v|m>/<id>/e/<eid>[?query]."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ConfigError(f"not an https Onshape document URL: {url!r}")
    match = _URL_PATH.match(parsed.path)
    if not match:
        raise ConfigError(
            "Onshape URL must look like https://cad.onshape.com/documents/<documentId>/v/"
            f"<versionId>/e/<elementId>; got path {parsed.path!r}"
        )
    port = f":{parsed.port}" if parsed.port else ""
    return OnshapeRef(
        base_url=f"https://{parsed.hostname.lower()}{port}",
        document_id=match["did"],
        wvm=match["wvm"],
        wvm_id=match["wvmid"],
        element_id=match["eid"],
    )


def make_ref(base_url: str, document_id: str, wvm: str, wvm_id: str, element_id: str) -> OnshapeRef:
    for label, value in (("document_id", document_id), ("reference_id", wvm_id), ("element_id", element_id)):
        if not isinstance(value, str) or not _ID_RE.match(value):
            raise ConfigError(f"{label} must be a 24-character lowercase hex Onshape id; got {value!r}")
    if wvm not in ("w", "v", "m"):
        raise ConfigError(f"reference_type must be one of w, v, m; got {wvm!r}")
    return OnshapeRef(normalize_base_url(base_url), document_id, wvm, wvm_id, element_id)
