"""Read-only Onshape REST client.

Security properties (see docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md, section 6):

* Credentials come only from the ONSHAPE_ACCESS_KEY / ONSHAPE_SECRET_KEY environment variables.
* Authentication uses HTTP Basic auth with the API key pair, the scheme documented in Onshape's
  OpenAPI specification (securitySchemes.BasicAuth: "API Keys (key as username and secret as
  password)"). Credentials therefore travel only inside TLS to an allowlisted host.
* The Authorization header is attached per request, and only when the request host is in the
  allowlist. ``requests`` session-level auth is never used, redirects are never followed
  automatically, and pagination / redirect targets outside the allowlist are refused.
* Only GET requests are implemented. There is no code path that writes to Onshape.
* Every error message and log record passes through ``redact`` so neither key, nor the encoded
  Authorization value, can appear in output.
"""

from __future__ import annotations

import base64
import logging
import os
import random
import time
from typing import Any, Callable
from urllib.parse import urljoin, urlparse

import requests

from . import __version__
from .errors import (
    AuthenticationError,
    CredentialsMissingError,
    MalformedResponseError,
    NetworkError,
    NotFoundError,
    OnshapeAPIError,
    PermissionDeniedError,
    RateLimitError,
    UntrustedHostError,
)
from .urls import check_base_url, host_allowed

LOG = logging.getLogger("billiebot_onshape.client")

ENV_ACCESS_KEY = "ONSHAPE_ACCESS_KEY"
ENV_SECRET_KEY = "ONSHAPE_SECRET_KEY"
ENV_BASE_URL = "ONSHAPE_BASE_URL"

ACCEPT_JSON = "application/json;charset=UTF-8; qs=0.09"
USER_AGENT = f"billiebot-onshape/{__version__}"
REDACTED = "***REDACTED***"


class _RedactingFilter(logging.Filter):
    def __init__(self, secrets: list[str]):
        super().__init__()
        self._secrets = [s for s in secrets if s]

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        for secret in self._secrets:
            if secret in message:
                message = message.replace(secret, REDACTED)
        record.msg, record.args = message, ()
        return True


class OnshapeClient:
    """Minimal read-only client with timeouts, bounded retries and credential hygiene."""

    def __init__(
        self,
        base_url: str,
        access_key: str,
        secret_key: str,
        *,
        api_version: str = "v17",
        allowed_hosts: list[str] | tuple[str, ...] = ("cad.onshape.com",),
        connect_timeout_s: float = 10.0,
        read_timeout_s: float = 60.0,
        max_retries: int = 4,
        backoff_initial_s: float = 1.0,
        max_retry_after_s: float = 60.0,
        max_redirects: int = 3,
        session: requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if not access_key or not secret_key:
            raise CredentialsMissingError("Onshape access key and secret key must both be non-empty")
        self._allowed_hosts = tuple(allowed_hosts)
        self.base_url = check_base_url(base_url, self._allowed_hosts)
        self.api_version = api_version
        self._timeout = (float(connect_timeout_s), float(read_timeout_s))
        self._max_retries = max(0, int(max_retries))
        self._backoff = float(backoff_initial_s)
        self._max_retry_after = float(max_retry_after_s)
        self._max_redirects = int(max_redirects)
        self._sleep = sleep
        token = base64.b64encode(f"{access_key}:{secret_key}".encode()).decode("ascii")
        self.__auth_header = f"Basic {token}"
        self.__secrets = [access_key, secret_key, token]
        self._session = session or requests.Session()
        # Never let requests attach credentials on its own (e.g. from ~/.netrc).
        self._session.auth = None
        LOG.addFilter(_RedactingFilter(self.__secrets))
        self.request_count = 0

    # -- construction -----------------------------------------------------------------------

    @classmethod
    def from_env(cls, base_url: str | None = None, **kwargs: Any) -> "OnshapeClient":
        access = os.environ.get(ENV_ACCESS_KEY, "")
        secret = os.environ.get(ENV_SECRET_KEY, "")
        missing = [name for name, value in ((ENV_ACCESS_KEY, access), (ENV_SECRET_KEY, secret)) if not value]
        if missing:
            raise CredentialsMissingError(
                "Onshape credentials are not configured: missing environment variable(s) "
                + ", ".join(missing)
                + ". See tools/onshape/README.md, 'Configuring credentials'."
            )
        resolved_base = base_url or os.environ.get(ENV_BASE_URL) or "https://cad.onshape.com"
        return cls(resolved_base, access, secret, **kwargs)

    def __repr__(self) -> str:  # never include credentials
        return f"OnshapeClient(base_url={self.base_url!r}, api_version={self.api_version!r})"

    __str__ = __repr__

    # -- helpers ----------------------------------------------------------------------------

    def redact(self, text: str) -> str:
        for secret in self.__secrets:
            if secret and secret in text:
                text = text.replace(secret, REDACTED)
        return text

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            raise ValueError("API path must start with '/'")
        return f"{self.base_url}/api/{self.api_version}{path}"

    def _headers_for(self, url: str) -> dict[str, str]:
        headers = {"Accept": ACCEPT_JSON, "User-Agent": USER_AGENT}
        parsed = urlparse(url)
        if parsed.scheme == "https" and host_allowed(parsed.hostname, self._allowed_hosts):
            headers["Authorization"] = self.__auth_header
        else:  # pragma: no cover - guarded by callers, kept as defence in depth
            raise UntrustedHostError(f"refusing to send credentials to {parsed.hostname!r}")
        return headers

    def _retry_delay(self, attempt: int, response: requests.Response | None) -> float:
        if response is not None:
            retry_after = response.headers.get("Retry-After")
            if retry_after:
                try:
                    return min(max(float(retry_after), 0.0), self._max_retry_after)
                except ValueError:
                    pass
        jitter = random.uniform(0.0, 0.25 * self._backoff)
        return min(self._backoff * (2 ** attempt) + jitter, self._max_retry_after)

    def _body_snippet(self, response: requests.Response) -> str:
        try:
            text = response.text or ""
        except Exception:  # pragma: no cover
            text = ""
        return self.redact(text[:300].replace("\n", " "))

    # -- requests ---------------------------------------------------------------------------

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET an API path (relative to /api/<version>) and return decoded JSON."""
        return self._get_url_json(self._url(path), params, label=path)

    def get_json_paginated(self, path: str, params: dict[str, Any] | None = None, items_key: str = "items") -> dict[str, Any]:
        """Follow Onshape 'next' links (same allowlisted host only) and merge ``items``."""
        first = self.get_json(path, params)
        if not isinstance(first, dict) or items_key not in first:
            raise MalformedResponseError(f"GET {path}: expected an object with '{items_key}'")
        items = list(first.get(items_key) or [])
        next_url = first.get("next")
        pages = 1
        while next_url:
            pages += 1
            if pages > 200:
                raise MalformedResponseError(f"GET {path}: pagination exceeded 200 pages")
            target = urljoin(self.base_url + "/", next_url)
            parsed = urlparse(target)
            if parsed.scheme != "https" or not host_allowed(parsed.hostname, self._allowed_hosts):
                raise UntrustedHostError(f"pagination link points to untrusted host {parsed.hostname!r}")
            page = self._get_url_json(target, None, label=f"{path} (page {pages})")
            if not isinstance(page, dict):
                raise MalformedResponseError(f"GET {path}: malformed page {pages}")
            items.extend(page.get(items_key) or [])
            next_url = page.get("next")
        merged = dict(first)
        merged[items_key] = items
        merged["next"] = None
        return merged

    def _get_url_json(self, url: str, params: dict[str, Any] | None, label: str) -> Any:
        redirects = 0
        attempt = 0
        while True:
            headers = self._headers_for(url)
            try:
                self.request_count += 1
                response = self._session.get(
                    url, params=params, headers=headers, timeout=self._timeout, allow_redirects=False
                )
            except requests.Timeout as exc:
                if attempt < self._max_retries:
                    delay = self._retry_delay(attempt, None)
                    LOG.warning("GET %s timed out; retry %d/%d in %.1fs", label, attempt + 1, self._max_retries, delay)
                    self._sleep(delay)
                    attempt += 1
                    continue
                raise NetworkError(f"GET {label}: timed out after {attempt + 1} attempt(s): {self.redact(type(exc).__name__)}") from None
            except requests.RequestException as exc:
                if attempt < self._max_retries:
                    delay = self._retry_delay(attempt, None)
                    LOG.warning("GET %s network error (%s); retry %d/%d in %.1fs", label, type(exc).__name__, attempt + 1, self._max_retries, delay)
                    self._sleep(delay)
                    attempt += 1
                    continue
                raise NetworkError(f"GET {label}: network failure after {attempt + 1} attempt(s): {self.redact(type(exc).__name__)}") from None

            status = response.status_code
            LOG.debug("GET %s -> HTTP %s", label, status)
            if status == 200:
                try:
                    return response.json()
                except ValueError:
                    raise MalformedResponseError(f"GET {label}: response is not valid JSON", status) from None
            if status in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")
                if not location:
                    raise MalformedResponseError(f"GET {label}: redirect without Location", status)
                target = urljoin(url, location)
                parsed = urlparse(target)
                if parsed.scheme != "https" or not host_allowed(parsed.hostname, self._allowed_hosts):
                    raise UntrustedHostError(
                        f"GET {label}: redirect to untrusted host {parsed.hostname!r} refused "
                        "(credentials are never forwarded outside the allowlist)", status
                    )
                redirects += 1
                if redirects > self._max_redirects:
                    raise OnshapeAPIError(f"GET {label}: too many redirects", status)
                url, params = target, None
                continue
            if status == 401:
                raise AuthenticationError(
                    f"GET {label}: HTTP 401 - authentication failed. Check that the API key pair in "
                    f"{ENV_ACCESS_KEY}/{ENV_SECRET_KEY} is valid and not revoked.", status
                )
            if status == 403:
                raise PermissionDeniedError(
                    f"GET {label}: HTTP 403 - the API key lacks permission for this document or "
                    "operation. Document read access is required; do not broaden key scope without "
                    "review.", status
                )
            if status == 404:
                raise NotFoundError(f"GET {label}: HTTP 404 - not found. {self._body_snippet(response)}", status)
            if status == 429 or 500 <= status < 600:
                if attempt < self._max_retries:
                    delay = self._retry_delay(attempt, response)
                    LOG.warning("GET %s -> HTTP %s; retry %d/%d in %.1fs", label, status, attempt + 1, self._max_retries, delay)
                    self._sleep(delay)
                    attempt += 1
                    continue
                if status == 429:
                    raise RateLimitError(f"GET {label}: HTTP 429 - rate limited after {attempt + 1} attempt(s)", status)
                raise OnshapeAPIError(f"GET {label}: HTTP {status} after {attempt + 1} attempt(s). {self._body_snippet(response)}", status)
            raise OnshapeAPIError(f"GET {label}: unexpected HTTP {status}. {self._body_snippet(response)}", status)
