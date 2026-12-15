# Fission for Codex

A Codex plugin: the `fission-cli` skill and Fission's MCP server (`fission_cli mcp`). Install `fission_cli` on `PATH`, then:

```bash
codex plugin marketplace add fission-systems/fission-integrations
codex plugin add fission@fission
```

Without the plugin, the MCP server alone is one line: `codex mcp add fission -- fission_cli mcp`.
