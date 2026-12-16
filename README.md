# Fission integrations

Adapters that let other tools drive [Fission](https://github.com/fission-systems/Fission), the binary analysis toolkit, through its CLI (`fission_cli`). Every integration here does the same two things: it starts Fission's MCP server (`fission_cli mcp`, 27 tools from `info`, `list_functions`, `decompile` and `xrefs` to `verify`, `call`, `sandbox` and `patch`) and, where the tool has skills, ships the `fission-cli` usage skill. None of them bundles a binary: install `fission_cli` first (Homebrew, Scoop, the GitHub release, `mise use github:fission-systems/Fission`, or `fission-systems/setup-fission` in CI).

| Tool | Path | Install |
|---|---|---|
| Claude Code | [`integrations/claude-code`](integrations/claude-code) | `/plugin marketplace add fission-systems/fission-integrations`, then `/plugin install fission@fission` |
| Codex | [`integrations/codex`](integrations/codex) | `codex plugin marketplace add fission-systems/fission-integrations`, then `codex plugin add fission@fission` |
| Cursor | [`integrations/cursor`](integrations/cursor) | Add this repository as a plugin marketplace (`.cursor-plugin/marketplace.json`) |
| OpenCode | [`integrations/opencode`](integrations/opencode) | Copy `opencode.json`'s `mcp` entry and `skills/` into your project (see its README) |
| Orca | [`integrations/orca`](integrations/orca) | Orca → Plugins: `fission-systems/orca-fission` (published from this folder) |
| Sublime Text | [`integrations/sublime`](integrations/sublime) | Package Control: `Fission` (published from this folder through `fission-systems/sublime-fission`); decompiles in the editor, no MCP |

## One release, one version

`FISSION_VERSION` names the Fission release every integration is checked against. Plugin versions follow it, and each copy of the skill is the output of that release's `fission_cli skill`, byte for byte. When Fission publishes a release, its release pipeline dispatches `.github/workflows/release.yml` here: it installs that release, runs `scripts/sync.py`, runs the tests on Linux, macOS and Windows, and commits the result (`fission-systems/orca-fission` then mirrors `integrations/orca` and tags it). Nothing here is edited by hand that the CLI already defines.

```bash
scripts/sync.py --check                   # does everything match FISSION_VERSION's fission_cli?
python3 -m unittest discover -s tests -v  # manifests, MCP handshake, skill copies, versions
```

Both need `fission_cli` of the pinned release on `PATH` (or `FISSION_CLI=/path/to/fission_cli` for the tests).

## Adding an integration

Put it in `integrations/<tool>/`, start the server as `fission_cli mcp`, list any skill copy in `scripts/sync.py` (`SKILL_COPIES`) and any versioned manifest in `VERSIONED`, and extend `tests/test_integrations.py` so its MCP config is checked. Tools that need a manifest at a repository root (Orca's community catalog, Scoop buckets, asdf plugins) are developed here or in their own small repository and published from CI.

## License

Apache-2.0
