# Fission for Orca

An Orca plugin that offers Fission's MCP server (`fission_cli mcp`) to the agents Orca launches. It is declarative: no code runs in Orca, the plugin only declares the server. Install `fission_cli` on `PATH`.

Orca's community catalog reads a plugin from the root of its own repository, so CI publishes this folder to [`fission-systems/orca-fission`](https://github.com/fission-systems/orca-fission) and tags it with the plugin version. Edit it here, not there.

```bash
orca plugin validate integrations/orca
```
