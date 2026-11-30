"""Secure feasibility probe for CAD mesh export (STL) - section 5 of the 2026-11-30 review.

Finding (2026-11-30, API v17): ``GET /parts/d/{did}/v/{vid}/e/{eid}/partid/{pid}/stl`` answers
HTTP 307 to ``https://cad-usw2.onshape.com/modelexport?...`` - a regional Onshape export server, a
DIFFERENT ORIGIN from the configured API host. The redirect URL carries no signature; an
unauthenticated GET of it returns HTTP 401. Downloading therefore requires sending the Onshape API
credentials to a second origin, which the approved security conditions forbid. Mesh download is
deferred; no credential-forwarding code path exists.

This module only (1) requests the STL endpoint on the allowlisted API host WITHOUT following the
redirect, (2) validates the redirect target (HTTPS, host pattern) before contacting it, and (3)
probes the target WITHOUT any credentials or cookies. Redirect URLs are treated as sensitive: only
scheme, host and the first path segment are ever reported.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import requests

from .client import ACCEPT_JSON, USER_AGENT, OnshapeClient
from .errors import MalformedResponseError, UntrustedHostError

ONSHAPE_EXPORT_HOST_PATTERNS = ("cad.onshape.com", "cad-*.onshape.com")


@dataclass
class MeshProbe:
    status: int
    redirect_scheme: str | None = None
    redirect_host: str | None = None
    redirect_path_prefix: str | None = None
    redirect_same_origin: bool | None = None
    redirect_host_is_onshape: bool | None = None
    unauthenticated_status: int | None = None
    feasible_without_credential_forwarding: bool = False
    conclusion: str = ""


def describe_url(url: str) -> tuple[str, str | None, str]:
    """(scheme, host, first path segment) - never the query string or the full path."""
    u = urlparse(url)
    first = "/" + (u.path.strip("/").split("/")[0] if u.path.strip("/") else "")
    return u.scheme, u.hostname, first


def validate_redirect(base_url: str, location: str, allowed_patterns: tuple[str, ...] = ONSHAPE_EXPORT_HOST_PATTERNS) -> tuple[str, bool]:
    """Resolve and validate a redirect target BEFORE any request is made to it.

    Returns (absolute target, same_origin). Raises UntrustedHostError for non-HTTPS targets or
    hosts outside the narrowly scoped Onshape patterns."""
    target = urljoin(base_url + "/", location)
    t, b = urlparse(target), urlparse(base_url)
    if t.scheme != "https":
        raise UntrustedHostError(f"redirect to non-HTTPS URL refused (scheme {t.scheme!r})")
    if not t.hostname or not any(fnmatch.fnmatchcase(t.hostname, p) for p in allowed_patterns):
        raise UntrustedHostError(f"redirect to host {t.hostname!r} refused: not an Onshape export host")
    same = (t.scheme, t.hostname, t.port) == (b.scheme, b.hostname, b.port)
    return target, same


def probe_stl_export(client: OnshapeClient, document_id: str, wvm: str, wvm_id: str, element_id: str, part_id: str,
                     session: requests.Session | None = None) -> MeshProbe:
    path = f"/parts/d/{document_id}/{wvm}/{wvm_id}/e/{element_id}/partid/{part_id}/stl"
    url = client._url(path)
    headers = client._headers_for(url)          # Authorization only for the allowlisted API host
    headers["Accept"] = "application/octet-stream"
    sess = client._session
    resp = sess.get(url, params={"units": "meter", "mode": "binary", "grouping": "true"}, headers=headers,
                    timeout=client._timeout, allow_redirects=False)
    probe = MeshProbe(status=resp.status_code)
    if resp.status_code == 200:
        probe.feasible_without_credential_forwarding = True
        probe.conclusion = "STL served directly by the API host: mesh export feasible without cross-origin requests."
        return probe
    location = resp.headers.get("Location")
    if resp.status_code not in (301, 302, 303, 307, 308) or not location:
        probe.conclusion = f"unexpected response HTTP {resp.status_code}; mesh export not attempted"
        return probe
    scheme, host, prefix = describe_url(urljoin(url, location))
    probe.redirect_scheme, probe.redirect_host, probe.redirect_path_prefix = scheme, host, prefix
    try:
        target, same = validate_redirect(client.base_url, location)
    except UntrustedHostError as exc:
        probe.redirect_host_is_onshape = False
        probe.conclusion = f"redirect target refused before any request: {exc}"
        return probe
    probe.redirect_host_is_onshape = True
    probe.redirect_same_origin = same
    if same:
        probe.conclusion = "redirect stays on the API origin: the existing client may follow it with credentials."
        probe.feasible_without_credential_forwarding = True
        return probe
    anon = session or requests.Session()
    anon.auth = None
    anon.trust_env = False                       # no ~/.netrc, no proxies injecting credentials
    anon.cookies.clear()
    r2 = anon.get(target, headers={"Accept": "application/octet-stream", "User-Agent": USER_AGENT}, timeout=client._timeout,
                  allow_redirects=False)
    probe.unauthenticated_status = r2.status_code
    if r2.status_code == 200:
        probe.feasible_without_credential_forwarding = True
        probe.conclusion = ("cross-origin target serves the file without credentials (pre-signed download): feasible with an "
                            "anonymous request; credentials are never forwarded.")
    else:
        probe.conclusion = (f"cross-origin Onshape export host {host} requires authentication (HTTP {r2.status_code} without "
                            "credentials). Downloading would require forwarding the API key to a second origin, which is not "
                            "authorised: mesh export DEFERRED.")
    return probe


__all__ = ["MeshProbe", "probe_stl_export", "validate_redirect", "describe_url", "ACCEPT_JSON", "MalformedResponseError"]
