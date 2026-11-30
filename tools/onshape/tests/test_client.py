"""API client: credentials, failures, retries, redaction and host safety - all without network."""

from __future__ import annotations

import base64
import logging

import pytest
import requests

from billiebot_onshape.client import OnshapeClient
from billiebot_onshape.errors import (
    AuthenticationError,
    CredentialsMissingError,
    MalformedResponseError,
    NetworkError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    UntrustedHostError,
)

ACCESS = "AKtestACCESSkey0123456789"
SECRET = "SKtestSECRETkey_abcdefghijklmnopqrstuvwxyz0123"
TOKEN = base64.b64encode(f"{ACCESS}:{SECRET}".encode()).decode()


class FakeResponse:
    def __init__(self, status=200, json_data=None, text=None, headers=None):
        self.status_code = status
        self._json = json_data
        self.text = text if text is not None else ("" if json_data is None else "json")
        self.headers = headers or {}

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.auth = None

    def get(self, url, params=None, headers=None, timeout=None, allow_redirects=True):
        self.calls.append({"url": url, "params": params, "headers": dict(headers or {}), "timeout": timeout,
                           "allow_redirects": allow_redirects})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def make(responses, **kw):
    session = FakeSession(responses)
    sleeps = []
    client = OnshapeClient("https://cad.onshape.com", ACCESS, SECRET, session=session, sleep=sleeps.append,
                           backoff_initial_s=0.01, **kw)
    return client, session, sleeps


def test_missing_credentials(monkeypatch):
    monkeypatch.delenv("ONSHAPE_ACCESS_KEY", raising=False)
    monkeypatch.setenv("ONSHAPE_SECRET_KEY", SECRET)
    with pytest.raises(CredentialsMissingError) as err:
        OnshapeClient.from_env()
    assert "ONSHAPE_ACCESS_KEY" in str(err.value)
    assert SECRET not in str(err.value)


def test_success_uses_basic_auth_timeouts_and_no_redirects():
    client, session, _ = make([FakeResponse(200, {"ok": 1})])
    assert client.get_json("/documents/d/x/versions/y") == {"ok": 1}
    call = session.calls[0]
    assert call["url"] == "https://cad.onshape.com/api/v17/documents/d/x/versions/y"
    assert call["headers"]["Authorization"] == f"Basic {TOKEN}"
    assert call["allow_redirects"] is False and call["timeout"] == (10.0, 60.0)
    assert session.auth is None  # never session-level auth


@pytest.mark.parametrize("status,exc", [(401, AuthenticationError), (403, PermissionDeniedError), (404, NotFoundError)])
def test_http_errors_not_retried(status, exc):
    client, session, sleeps = make([FakeResponse(status, text="denied")])
    with pytest.raises(exc):
        client.get_json("/x")
    assert len(session.calls) == 1 and not sleeps


def test_rate_limit_honours_retry_after_then_succeeds():
    client, session, sleeps = make([FakeResponse(429, headers={"Retry-After": "3"}), FakeResponse(200, {"ok": True})])
    assert client.get_json("/x") == {"ok": True}
    assert sleeps == [3.0]


def test_rate_limit_retry_after_is_capped_and_bounded():
    client, session, sleeps = make([FakeResponse(429, headers={"Retry-After": "9999"})] * 3, max_retries=2, max_retry_after_s=5)
    with pytest.raises(RateLimitError):
        client.get_json("/x")
    assert sleeps == [5.0, 5.0] and len(session.calls) == 3


def test_server_error_retried_with_backoff():
    client, session, sleeps = make([FakeResponse(503, text="busy"), FakeResponse(502, text="busy"), FakeResponse(200, {"a": 1})])
    assert client.get_json("/x") == {"a": 1}
    assert len(sleeps) == 2 and sleeps[1] > sleeps[0] * 1.2


def test_network_timeout_bounded():
    client, session, sleeps = make([requests.Timeout("t")] * 3, max_retries=2)
    with pytest.raises(NetworkError):
        client.get_json("/x")
    assert len(session.calls) == 3 and len(sleeps) == 2


def test_connection_error_then_success():
    client, session, _ = make([requests.ConnectionError("down"), FakeResponse(200, {"ok": 1})])
    assert client.get_json("/x") == {"ok": 1}


def test_malformed_json():
    client, _, _ = make([FakeResponse(200, None, text="<html>")])
    with pytest.raises(MalformedResponseError):
        client.get_json("/x")


def test_redirect_to_untrusted_host_refused_without_forwarding_credentials():
    client, session, _ = make([FakeResponse(307, headers={"Location": "https://evil.example/steal"})])
    with pytest.raises(UntrustedHostError):
        client.get_json("/x")
    assert len(session.calls) == 1  # never requested the foreign host


def test_redirect_within_allowlist_followed():
    client, session, _ = make([FakeResponse(302, headers={"Location": "/api/v17/other"}), FakeResponse(200, {"ok": 2})])
    assert client.get_json("/x") == {"ok": 2}
    assert session.calls[1]["url"] == "https://cad.onshape.com/api/v17/other"


def test_pagination_refuses_foreign_next_link():
    client, session, _ = make([FakeResponse(200, {"items": [1], "next": "https://evil.example/page2"})])
    with pytest.raises(UntrustedHostError):
        client.get_json_paginated("/metadata/x")


def test_pagination_merges_items():
    client, _, _ = make([FakeResponse(200, {"items": [1], "next": "https://cad.onshape.com/api/v17/m?offset=1"}),
                         FakeResponse(200, {"items": [2], "next": None})])
    assert client.get_json_paginated("/m")["items"] == [1, 2]


def test_untrusted_base_url_rejected():
    with pytest.raises(UntrustedHostError):
        OnshapeClient("https://evil.example", ACCESS, SECRET, session=FakeSession([]))


def test_credentials_redacted_everywhere(caplog):
    client, _, _ = make([FakeResponse(500, text=f"echo {ACCESS} {SECRET} {TOKEN}")] * 2, max_retries=1)
    with caplog.at_level(logging.DEBUG, logger="billiebot_onshape"):
        with pytest.raises(Exception) as err:
            client.get_json("/x")
        logging.getLogger("billiebot_onshape.client").warning("leak attempt %s %s", ACCESS, SECRET)
    for text in (str(err.value), repr(client), str(client), caplog.text):
        assert ACCESS not in text and SECRET not in text and TOKEN not in text
    assert "REDACTED" in str(err.value)
