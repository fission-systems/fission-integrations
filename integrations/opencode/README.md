# Fission for OpenCode

OpenCode reads MCP servers from `opencode.json` and skills from `.opencode/skills/`. With `fission_cli` on `PATH`, in your project:

```bash
curl -fsSLO https://raw.githubusercontent.com/fission-systems/fission-integrations/main/integrations/opencode/opencode.json   # or merge its "mcp" entry into yours
mkdir -p .opencode/skills/fission-cli
fission_cli skill > .opencode/skills/fission-cli/SKILL.md
```

`opencode.json` uses the OpenCode 2 shape (`mcp.servers.<name>`). OpenCode 1 takes `"mcp": {"fission": {"type": "local", "command": ["fission_cli", "mcp"], "enabled": true}}`.

`fission_cli skill` prints the guide that matches the CLI you run, which is why the skill here is the same text.
