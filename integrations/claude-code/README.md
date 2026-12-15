# Fission for Claude Code

A Claude Code plugin that adds two things: the `fission-cli` skill (how to inspect a binary, recover pseudocode and disassembly, follow strings and calls, and check findings by emulation with `fission_cli`) and Fission's MCP server (`fission_cli mcp`) with tools such as `info`, `list_functions`, `decompile`, `xrefs`, `verify`, `strings`, `call` and `patch`.

Install `fission_cli` first and make sure it is on `PATH`, then:

```
/plugin marketplace add fission-systems/fission-integrations
/plugin install fission@fission
```

The skill is the output of `fission_cli skill` for the release in `FISSION_VERSION`; it is regenerated, not edited.
