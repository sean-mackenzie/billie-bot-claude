#!/usr/bin/env python3
"""Compute the dependency closure of a deployment profile from package.xml (T08 groundwork).

For a profile's runtime roots, reports:
  * the in-workspace packages pulled in (recursive over depend / build_depend / exec_depend /
    build_export_depend; test_depend is reported separately);
  * the external (rosdep) keys of that closure.

It reads only package.xml files. A successful closure or selective build does NOT qualify a
profile (see profiles.yaml).

    python tools/deployment/profile_closure.py [PROFILE ...] [--packages-up-to-args]
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

RUNTIME_TAGS = ("depend", "build_depend", "exec_depend", "build_export_depend", "buildtool_depend")


def read_packages(src: Path) -> dict[str, dict[str, set[str]]]:
    pkgs: dict[str, dict[str, set[str]]] = {}
    for px in sorted(src.glob("*/package.xml")):
        root = ET.parse(px).getroot()
        deps: dict[str, set[str]] = {"runtime": set(), "test": set()}
        for el in root:
            if el.tag in RUNTIME_TAGS:
                deps["runtime"].add(el.text.strip())
            elif el.tag == "test_depend":
                deps["test"].add(el.text.strip())
        pkgs[root.findtext("name").strip()] = deps
    return pkgs


def closure(pkgs: dict[str, dict[str, set[str]]], roots: list[str], include_test: bool = False) -> tuple[list[str], list[str]]:
    unknown = [r for r in roots if r not in pkgs]
    if unknown:
        raise KeyError(f"unknown workspace packages: {unknown}")
    seen: set[str] = set()
    external: set[str] = set()
    stack = list(roots)
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        deps = pkgs[p]["runtime"] | (pkgs[p]["test"] if include_test else set())
        for d in deps:
            (stack.append(d) if d in pkgs else external.add(d))
    return sorted(seen), sorted(external)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("profiles", nargs="*")
    ap.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--with-test", action="store_true", help="also follow test_depend")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load((a.repo_root / "tools/deployment/profiles.yaml").read_text())
    pkgs = read_packages(a.repo_root / cfg["workspace"])
    for name in a.profiles or list(cfg["profiles"]):
        roots = cfg["profiles"][name]["runtime_roots"]
        roots = sorted(pkgs) if roots == ["ALL"] else roots
        inner, ext = closure(pkgs, roots, a.with_test)
        extra = sorted(set(inner) - set(roots))
        print(f"{name}: roots {len(roots)} -> closure {len(inner)}/{len(pkgs)} workspace packages")
        print(f"  pulled in beyond roots: {extra or '-'}")
        print(f"  external rosdep keys ({len(ext)}): {' '.join(ext)}")
        print(f"  selective build: colcon build --packages-up-to {' '.join(roots)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
