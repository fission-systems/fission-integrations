"""Checks every integration against the fission_cli on PATH (or $FISSION_CLI).

Run: python3 -m unittest discover -s tests -v

- every marketplace lists plugins that exist;
- every MCP config starts `fission_cli mcp`, and that server answers
  initialize and tools/list;
- every copy of the usage skill is `fission_cli skill`, byte for byte;
- plugin versions follow FISSION_VERSION, which is what fission_cli reports.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sync  # noqa: E402

CLI = os.environ.get("FISSION_CLI") or shutil.which("fission_cli")


def load(rel: str):
    return json.loads((ROOT / rel).read_text())


def mcp_configs() -> dict[str, tuple[str, list[str]]]:
    """Every place an integration declares the Fission MCP server -> (command, args)."""
    found = {}
    for rel in ("integrations/claude-code/.mcp.json", "integrations/codex/.mcp.json",
                "integrations/cursor/mcp.json"):
        server = load(rel)["mcpServers"]["fission"]
        found[rel] = (server["command"], server.get("args", []))
    oc = load("integrations/opencode/opencode.json")["mcp"]["servers"]["fission"]
    assert oc["type"] == "local"
    found["integrations/opencode/opencode.json"] = (oc["command"][0], oc["command"][1:])
    for server in load("integrations/orca/orca-plugin.json")["contributes"]["mcpServers"]:
        found["integrations/orca/orca-plugin.json"] = (server["command"], server.get("args", []))
    return found


def mcp_handshake(argv: list[str], timeout: float = 60.0) -> list[str]:
    """Start the server, send initialize + tools/list over stdio, return the tool names."""
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, cwd=ROOT)
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    try:
        def send(msg):
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", **msg}) + "\n")
            proc.stdin.flush()

        def answer(want_id):
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                msg = json.loads(line)
                if msg.get("id") == want_id:
                    if "error" in msg:
                        raise AssertionError(f"MCP error: {msg['error']}")
                    return msg["result"]
            raise AssertionError("fission_cli mcp closed stdout before answering")

        send({"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "fission-integrations-test", "version": "0"}}})
        init = answer(1)
        assert "tools" in init.get("capabilities", {}), init
        send({"method": "notifications/initialized"})
        send({"id": 2, "method": "tools/list"})
        return [t["name"] for t in answer(2)["tools"]]
    finally:
        timer.cancel()
        proc.kill()
        proc.wait()


class Layout(unittest.TestCase):
    def test_marketplaces_point_at_plugins(self):
        claude = load(".claude-plugin/marketplace.json")["plugins"]
        self.assertEqual([p["source"] for p in claude], ["./integrations/claude-code"])
        codex = load(".agents/plugins/marketplace.json")["plugins"]
        self.assertEqual([p["source"] for p in codex],
                         [{"source": "local", "path": "./integrations/codex"}])
        cursor = load(".cursor-plugin/marketplace.json")["plugins"]
        self.assertEqual([p["source"] for p in cursor], ["integrations/cursor"])
        for path, manifest in [("integrations/claude-code", ".claude-plugin/plugin.json"),
                               ("integrations/codex", ".codex-plugin/plugin.json"),
                               ("integrations/cursor", ".cursor-plugin/plugin.json")]:
            self.assertEqual(load(f"{path}/{manifest}")["name"], "fission", path)

    def test_manifest_paths_exist(self):
        codex = load("integrations/codex/.codex-plugin/plugin.json")
        cursor = load("integrations/cursor/.cursor-plugin/plugin.json")
        orca = load("integrations/orca/orca-plugin.json")
        for base, rel in [("integrations/codex", codex["skills"]),
                          ("integrations/codex", codex["mcpServers"]),
                          ("integrations/cursor", cursor["skills"]),
                          ("integrations/cursor", cursor["mcpServers"]),
                          ("integrations/cursor", cursor["logo"]),
                          ("integrations/orca", orca["icon"])]:
            self.assertTrue((ROOT / base / rel).exists(), f"{base}/{rel}")
        self.assertFalse(orca["id"].startswith("orca-"), "Orca reserves ids starting orca-")

    def test_every_mcp_config_runs_fission_cli_mcp(self):
        for rel, (command, args) in mcp_configs().items():
            self.assertEqual((command, args), ("fission_cli", ["mcp"]), rel)

    def test_versions_follow_fission_version(self):
        version = sync.plugin_version(sync.read_version())
        for rel in sync.VERSIONED:
            self.assertEqual(load(rel)["version"], version, rel)


@unittest.skipUnless(CLI, "fission_cli is not on PATH and FISSION_CLI is unset")
class AgainstRelease(unittest.TestCase):
    def test_cli_is_the_pinned_release(self):
        self.assertEqual(sync.cli_identity(CLI), sync.read_version())

    def test_skill_copies_match_the_cli(self):
        skill = subprocess.run([CLI, "skill"], check=True, capture_output=True, text=True).stdout
        self.assertTrue(skill.startswith("---\nname: fission-cli\n"), skill[:80])
        for rel in sync.SKILL_COPIES:
            self.assertEqual((ROOT / rel).read_text(), skill, f"{rel}: run scripts/sync.py")

    def test_mcp_server_answers(self):
        tools = mcp_handshake([CLI, "mcp"])
        for name in ("info", "list_functions", "decompile", "xrefs", "verify"):
            self.assertIn(name, tools)


class Harness(unittest.TestCase):
    """The handshake must fail on a server that is not an MCP server."""

    def test_handshake_rejects_a_non_server(self):
        python = sys.executable
        with self.assertRaises(AssertionError):
            mcp_handshake([python, "-c", "import sys; sys.stdin.readline()"], timeout=20)

    def test_version_pattern(self):
        self.assertEqual(sync.plugin_version("v1.2.0"), "1.2.0")
        self.assertEqual(sync.plugin_version("v1.3.0-rc.1"), "1.3.0-rc.1")
        with self.assertRaises(SystemExit):
            sync.plugin_version("1.2.0")
        self.assertIsNotNone(re.match(r"v\d", sync.read_version()))


if __name__ == "__main__":
    unittest.main()
