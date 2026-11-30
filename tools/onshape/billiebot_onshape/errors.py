"""Exception hierarchy. Each error carries the CLI exit code it maps to.

Exit codes (also documented in README.md):
    0  success, no validation FAIL
    1  completed, but validation reported at least one FAIL
    2  configuration error
    3  credentials missing
    4  authentication failed (HTTP 401)
    5  permission denied (HTTP 403)
    6  resource not found (HTTP 404)
    7  rate limited (HTTP 429 after bounded retries)
    8  network failure / timeout after bounded retries
    9  malformed API response
    10 other Onshape API error
    11 untrusted host (base URL, redirect or pagination target outside the allowlist)
    12 invalid geometry (malformed / non-rigid / reflected transform)
    13 offline run but required data is not in the local cache
    14 apply refused (approval hash missing or mismatched, or candidate not integration-ready)
"""

from __future__ import annotations


class BillieBotOnshapeError(Exception):
    exit_code = 10


class ConfigError(BillieBotOnshapeError):
    exit_code = 2


class CredentialsMissingError(BillieBotOnshapeError):
    exit_code = 3


class OnshapeAPIError(BillieBotOnshapeError):
    exit_code = 10

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class AuthenticationError(OnshapeAPIError):
    exit_code = 4


class PermissionDeniedError(OnshapeAPIError):
    exit_code = 5


class NotFoundError(OnshapeAPIError):
    exit_code = 6


class RateLimitError(OnshapeAPIError):
    exit_code = 7


class NetworkError(OnshapeAPIError):
    exit_code = 8


class MalformedResponseError(OnshapeAPIError):
    exit_code = 9


class UntrustedHostError(OnshapeAPIError):
    exit_code = 11


class GeometryError(BillieBotOnshapeError):
    exit_code = 12


class OfflineCacheMiss(BillieBotOnshapeError):
    exit_code = 13


class ApplyRefused(BillieBotOnshapeError):
    exit_code = 14
