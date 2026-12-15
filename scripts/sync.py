#!/usr/bin/env python3
"""Bring every integration in line with one Fission release.

The usage skill is not edited here: `fission_cli skill` prints it, so each
integration's copy is that output, byte for byte. Plugin versions follow the
Fission release in FISSION_VERSION.

    scripts/sync.py [--fission-cli PATH] [--version vX.Y.Z] [--check]

--version also rewrites FISSION_VERSION. --check changes nothing and exits 1
when a file would change (CI runs it this way).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^v(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)$")

# Copies of `fission_cli skill`.
SKILL_COPIES = [
    "integrations/claude-code/skills/fission-cli/SKILL.md",
    "integrations/codex/skills/fission-cli/SKILL.md",
    "integrations/cursor/skills/fission-cli/SKILL.md",
    "integrations/opencode/skills/fission-cli/SKILL.md",
]

# Manifests whose "version" is the Fission release without its "v".
VERSIONED = [
    "integrations/claude-code/.claude-plugin/plugin.json",
    "integrations/codex/.codex-plugin/plugin.json",
    "integrations/cursor/.cursor-plugin/plugin.json",
    "integrations/orca/orca-plugin.json",
]


def read_version() -> str:
    return (ROOT / "FISSION_VERSION").read_text().strip()


def plugin_version(tag: str) -> str:
    m = SEMVER.match(tag)
    if not m:
        raise SystemExit(f"{tag!r} is not a release tag like v1.2.0")
    return m.group(1)


def cli_identity(cli: str) -> str:
    """The tag `fission_cli --version` reports: `1.2.0 (v1.2.0, commit <sha>)`."""
    out = subprocess.run([cli, "--version"], check=True, capture_output=True, text=True).stdout
    m = re.search(r"\((v[^,]+), commit [0-9a-f]{40}\)", out)
    if not m:
        raise SystemExit(f"cannot read the release tag from `{cli} --version`: {out.strip()!r}")
    return m.group(1)


def planned(cli: str, tag: str) -> dict[str, str]:
    """Path -> wanted content for every file this script owns."""
    skill = subprocess.run([cli, "skill"], check=True, capture_output=True, text=True).stdout
    want = {"FISSION_VERSION": tag + "\n"}
    for rel in SKILL_COPIES:
        want[rel] = skill
    version = plugin_version(tag)
    for rel in VERSIONED:
        data = json.loads((ROOT / rel).read_text())
        data["version"] = version
        want[rel] = json.dumps(data, indent=2) + "\n"
    return want


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fission-cli", default=shutil.which("fission_cli") or "fission_cli")
    ap.add_argument("--version", help="release tag to sync to (default: FISSION_VERSION)")
    ap.add_argument("--check", action="store_true", help="report drift, change nothing")
    args = ap.parse_args()

    tag = args.version or read_version()
    got = cli_identity(args.fission_cli)
    if got != tag:
        print(f"{args.fission_cli} is {got}, not {tag}; install {tag} first", file=sys.stderr)
        return 2

    drift = []
    for rel, content in planned(args.fission_cli, tag).items():
        path = ROOT / rel
        if path.exists() and path.read_text() == content:
            continue
        drift.append(rel)
        if not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    verb = "out of date" if args.check else "updated"
    for rel in drift:
        print(f"{verb}: {rel}")
    if args.check and drift:
        print(f"run scripts/sync.py with fission_cli {tag} to fix", file=sys.stderr)
        return 1
    if not drift:
        print(f"in sync with {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
