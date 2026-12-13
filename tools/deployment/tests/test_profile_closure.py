"""Tests for the deployment-profile groundwork (T08). Closure counts were cross-checked against
`colcon list --packages-up-to` in billiebot-dev (2026-12-01; ci_simulation again 2026-12-12, INC-2)."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import profile_closure as pc  # noqa: E402

CFG = yaml.safe_load((HERE.parent / "profiles.yaml").read_text())
PKGS = pc.read_packages(REPO / CFG["workspace"])
REQUIRED_PROFILES = {"jetson_operational", "pi_operational", "jetson_commissioning", "pi_commissioning",
                     "development", "ci_simulation"}


def test_all_six_profiles_defined_with_existing_roots_and_assets() -> None:
    assert set(CFG["profiles"]) == REQUIRED_PROFILES
    src = REPO / CFG["workspace"]
    for name, prof in CFG["profiles"].items():
        roots = prof["runtime_roots"]
        assert roots == ["ALL"] or set(roots) <= set(PKGS), name
        for asset in prof.get("config_assets", []):
            assert (src / asset).is_file(), f"{name}: missing asset {asset}"
        for ep in prof["launch_entry_points"]:
            if ep.endswith(".launch.py") and "*" not in ep and "..." not in ep:
                pkg, launch = ep.split("/", 1)
                assert (src / pkg / "launch" / launch).is_file(), f"{name}: missing launch {ep}"


def test_closure_matches_colcon_reference() -> None:
    cases = {
        "jetson_operational": 9,  # colcon list --packages-up-to <roots> | wc -l
        "pi_operational": 9,
        "pi_commissioning": 10,
        # 5 since INC-2 (#104): billiebot_tests declares its E2 run-time dependencies billiebot_sim and
        # billiebot_common (SW Table 30-1: the mocked-integration closure contains tests, sim, common, ...)
        "ci_simulation": 5,
    }
    for name, expected in cases.items():
        inner, _ = pc.closure(PKGS, CFG["profiles"][name]["runtime_roots"])
        assert len(inner) == expected, name


def test_bringup_coupling_is_visible() -> None:
    """Documents the current architecture: billiebot_bringup pulls every subsystem package,
    so the Pi profile closure includes mission/navigation. This test should be updated when the
    V2 design splits bringup. It does not assert that the coupling is desirable."""
    pi, ext = pc.closure(PKGS, CFG["profiles"]["pi_operational"]["runtime_roots"])
    assert {"billiebot_mission", "billiebot_navigation"} <= set(pi)
    assert "behaviortree_cpp" in ext
    pi_wo_bringup, _ = pc.closure(PKGS, ["billiebot_perception", "billiebot_audio", "billiebot_cognition"])
    assert pi_wo_bringup == ["billiebot_audio", "billiebot_cognition", "billiebot_interfaces", "billiebot_perception"]


def test_unknown_root_is_an_error() -> None:
    try:
        pc.closure(PKGS, ["billiebot_nonexistent"])
    except KeyError:
        return
    raise AssertionError("unknown root accepted")
