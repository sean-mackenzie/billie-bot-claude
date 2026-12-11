#!/usr/bin/env python3
"""Canonical digest of the V2 interface definitions (V2-IF-005; see interface_register.yaml).

Canonical form, per V2 file listed in interface_register.yaml, in sorted path order:
    "<relative path>\\n" + definition lines with comments and surrounding whitespace removed,
    internal whitespace collapsed to one space, blank lines dropped, each followed by "\\n".
In InterfaceVersion.msg the value of DEFINITIONS_SHA256 is replaced by a fixed placeholder, so
the digest covers that file's fields and its VERSION but not itself.

SHA-256 over the UTF-8 bytes of the concatenation. Comment-only edits do not change the digest;
any change to a type, field, constant or separator does.

Usage (from the package directory):
    python3 scripts/interface_digest.py           # print the digest
    python3 scripts/interface_digest.py --check   # exit 1 if InterfaceVersion.msg disagrees
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

import yaml

PACKAGE_DIR = Path(__file__).resolve().parents[1]
VERSION_FILE = 'msg/InterfaceVersion.msg'
_DIGEST_LINE = re.compile(r'^(string\s+DEFINITIONS_SHA256\s*=\s*)"[^"]*"$')
_CONST = re.compile(r'^string\s+(VERSION|DEFINITIONS_SHA256)\s*=\s*"([^"]*)"')


def canonical_lines(text: str, *, is_version_file: bool = False) -> list[str]:
    out = []
    for raw in text.splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        line = ' '.join(line.split())
        if is_version_file:
            line = _DIGEST_LINE.sub(r'\1"<digest>"', line)
        out.append(line)
    return out


def v2_files(package_dir: Path = PACKAGE_DIR) -> list[str]:
    register = yaml.safe_load((package_dir / 'interface_register.yaml').read_text(encoding='utf-8'))
    return sorted(register['v2'])


def compute(package_dir: Path = PACKAGE_DIR) -> str:
    h = hashlib.sha256()
    for rel in v2_files(package_dir):
        text = (package_dir / rel).read_text(encoding='utf-8')
        h.update(f'{rel}\n'.encode())
        for line in canonical_lines(text, is_version_file=(rel == VERSION_FILE)):
            h.update(f'{line}\n'.encode())
    return h.hexdigest()


def declared(package_dir: Path = PACKAGE_DIR) -> dict[str, str]:
    """VERSION and DEFINITIONS_SHA256 as written in InterfaceVersion.msg."""
    found = {}
    for raw in (package_dir / VERSION_FILE).read_text(encoding='utf-8').splitlines():
        m = _CONST.match(raw.strip())
        if m:
            found[m.group(1)] = m.group(2)
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args(argv)
    digest = compute()
    print(digest)
    if args.check:
        decl = declared()
        if decl.get('DEFINITIONS_SHA256') != digest:
            print(f"InterfaceVersion.msg declares {decl.get('DEFINITIONS_SHA256')!r}", file=sys.stderr)
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
