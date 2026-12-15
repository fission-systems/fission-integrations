# Fission for Orca

An Orca plugin that offers Fission's MCP server (`fission_cli mcp`) to the agents Orca launches. It is declarative: no code runs in Orca, the plugin only declares the server. Install `fission_cli` on `PATH`.

Orca's community catalog reads a plugin from the root of its own repository, so [`fission-systems/orca-fission`](https://github.com/fission-systems/orca-fission) mirrors this folder from `main` and tags it with the plugin version (its own workflow; it needs no write access here). Edit it here, not there.

```bash
orca plugin validate integrations/orca
```
