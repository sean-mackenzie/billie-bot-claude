"""Mesh export probe: redirect validation BEFORE contact, no credential forwarding, no URL leakage."""

from __future__ import annotations

import pytest
import requests

from billiebot_onshape.client import OnshapeClient
from billiebot_onshape.errors import UntrustedHostError
from billiebot_onshape.mesh import describe_url, probe_stl_export, validate_redirect

KEY, SECRET = "AKfakeaccesskey000000000", "SKfakesecretkey00000000000000000000000000000000"
EXPORT = "https://cad-usw2.onshape.com/modelexport?documentId=d&partIds=p&units=meter&_m=secretish"


class Resp:
    def __init__(self, status, headers=None, content=b""):
        self.status_code, self.headers, self.content, self.text = status, headers or {}, content, ""


class RecordingSession(requests.Session):
    def __init__(self, responses):
        super().__init__()
        self.responses, self.calls = list(responses), []

    def get(self, url, **kw):  # noqa: D401 - test double
        self.calls.append((url, dict(kw.get("headers") or {}), self.auth, self.trust_env))
        return self.responses.pop(0)


def test_validate_redirect():
    target, same = validate_redirect("https://cad.onshape.com", EXPORT)
    assert target == EXPORT and same is False
    assert validate_redirect("https://cad.onshape.com", "/api/v17/x")[1] is True
    with pytest.raises(UntrustedHostError):
        validate_redirect("https://cad.onshape.com", "http://cad-usw2.onshape.com/modelexport")       # not HTTPS
    with pytest.raises(UntrustedHostError):
        validate_redirect("https://cad.onshape.com", "https://evil.example.com/modelexport")           # not Onshape
    with pytest.raises(UntrustedHostError):
        validate_redirect("https://cad.onshape.com", "https://cad-usw2.onshape.com.evil.com/x")        # suffix trick


def test_describe_url_never_leaks_query_or_path():
    scheme, host, first = describe_url(EXPORT)
    assert (scheme, host, first) == ("https", "cad-usw2.onshape.com", "/modelexport") and "secretish" not in str(first)


def test_probe_never_forwards_credentials_cross_origin():
    api = RecordingSession([Resp(307, {"Location": EXPORT})])
    anon = RecordingSession([Resp(401)])
    client = OnshapeClient("https://cad.onshape.com", KEY, SECRET, session=api)
    probe = probe_stl_export(client, "d", "v", "v1", "e", "p", session=anon)
    assert probe.status == 307 and probe.redirect_host == "cad-usw2.onshape.com" and probe.redirect_same_origin is False
    assert probe.unauthenticated_status == 401 and not probe.feasible_without_credential_forwarding
    assert "DEFERRED" in probe.conclusion and "secretish" not in probe.conclusion
    url, headers, _, _ = api.calls[0]
    assert url.startswith("https://cad.onshape.com/") and "Authorization" in headers            # API host only
    url2, headers2, auth2, trust2 = anon.calls[0]
    assert url2 == EXPORT and "Authorization" not in headers2 and auth2 is None and trust2 is False
    assert KEY not in repr(probe) and SECRET not in repr(probe)


def test_untrusted_redirect_is_refused_before_any_request():
    api = RecordingSession([Resp(302, {"Location": "https://evil.example.com/steal"})])
    anon = RecordingSession([])
    probe = probe_stl_export(OnshapeClient("https://cad.onshape.com", KEY, SECRET, session=api), "d", "v", "v1", "e", "p", session=anon)
    assert probe.redirect_host_is_onshape is False and anon.calls == [] and "refused" in probe.conclusion
