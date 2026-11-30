"""Version-specific URL parsing, host allowlisting and configuration loading."""

from __future__ import annotations

import pytest
import yaml

from billiebot_onshape.config import load_config
from billiebot_onshape.errors import ConfigError, UntrustedHostError
from billiebot_onshape.urls import check_base_url, host_allowed, parse_document_url

BASELINE = "https://cad.onshape.com/documents/439cd195743c883a476405ca/v/3d86b20da18c3e7ed1202307/e/d77358c1e0d9cf54845195ba"


def test_parse_version_url():
    ref = parse_document_url(BASELINE)
    assert (ref.document_id, ref.wvm, ref.wvm_id, ref.element_id) == (
        "439cd195743c883a476405ca", "v", "3d86b20da18c3e7ed1202307", "d77358c1e0d9cf54845195ba")
    assert ref.is_immutable and ref.url == BASELINE


def test_parse_url_with_query_and_trailing_slash():
    ref = parse_document_url(BASELINE + "/?renderMode=0")
    assert ref.element_id == "d77358c1e0d9cf54845195ba"


@pytest.mark.parametrize("url", [
    "http://cad.onshape.com/documents/439cd195743c883a476405ca/v/98f64c5c342d341a6092d086/e/d77358c1e0d9cf54845195ba",
    "https://cad.onshape.com/documents/439cd195743c883a476405ca/x/98f64c5c342d341a6092d086/e/d77358c1e0d9cf54845195ba",
    "https://cad.onshape.com/documents/439cd195/v/98f64c5c342d341a6092d086/e/d77358c1e0d9cf54845195ba",
    "not a url",
])
def test_bad_urls_rejected(url):
    with pytest.raises(ConfigError):
        parse_document_url(url)


def test_host_allowlist():
    assert host_allowed("cad.onshape.com", ["cad.onshape.com"])
    assert host_allowed("acme.onshape.com", ["*.onshape.com"])
    assert not host_allowed("cad.onshape.com.evil.example", ["cad.onshape.com", "*.onshape.com"])
    with pytest.raises(UntrustedHostError):
        check_base_url("https://evil.example", ["cad.onshape.com"])
    with pytest.raises(UntrustedHostError):
        check_base_url("http://cad.onshape.com", ["cad.onshape.com"])
    with pytest.raises(UntrustedHostError):
        check_base_url("https://user:pw@cad.onshape.com", ["cad.onshape.com"])


def test_config_loads_baseline(repo, monkeypatch):
    monkeypatch.delenv("ONSHAPE_BASE_URL", raising=False)
    cfg = load_config(repo_root=repo)
    assert cfg.ref.url == BASELINE
    required = {f.ros_frame for f in cfg.frames if f.required and f.ros_frame}
    assert required >= {"base_link", "chassis", "base_footprint", "left_wheel", "right_wheel", "laser_frame", "oakd_link",
                        "thermal_link", "imu_link", "mic_link"}
    assert "noir_link" not in required and cfg.excluded_frames == {"noir_link", "noir_link_optical"}
    assert "98f64c5c342d341a6092d086" in cfg.assembly["onshape"]["previous_reference_ids"]


def test_url_argument_overrides_config(repo):
    other = "https://cad.onshape.com/documents/439cd195743c883a476405ca/v/0000000000000000000000aa/e/d77358c1e0d9cf54845195ba"
    assert load_config(repo_root=repo, url=other).ref.wvm_id == "0000000000000000000000aa"


def test_workspace_refused_without_flag(repo):
    ws = BASELINE.replace("/v/", "/w/")
    with pytest.raises(ConfigError):
        load_config(repo_root=repo, url=ws)
    assert load_config(repo_root=repo, url=ws, allow_workspace=True).ref.wvm == "w"


def test_config_rejects_duplicate_mapping(tmp_config):
    data = yaml.safe_load((tmp_config / "frame_mapping.yaml").read_text())
    data["frames"].append(dict(data["frames"][1]))
    (tmp_config / "frame_mapping.yaml").write_text(yaml.safe_dump(data))
    with pytest.raises(ConfigError):
        load_config(config_dir=tmp_config)


def test_config_has_no_credential_fields(repo):
    import json

    for path in (repo / "tools/onshape/config").glob("*.yaml"):
        flat = json.dumps(yaml.safe_load(path.read_text())).lower()
        for key in ("access_key", "secret_key", "accesskey", "secretkey", "password", "token", "authorization"):
            assert f'"{key}"' not in flat, f"{path.name} contains a credential-like key {key!r}"
