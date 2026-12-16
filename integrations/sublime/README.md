# Fission for Sublime Text

Read the functions of an ELF, PE or Mach-O binary as C in Sublime Text. Pick a binary, pick one of its functions, and [Fission](https://github.com/fission-systems/Fission) decompiles it into a new tab with C highlighting. The same picker disassembles a function, and two more commands show the binary's metadata and strings.

The package runs the separately installed `fission_cli` and shows its output. It never runs code from the binary, and the package itself makes no network requests.

## Requirements

- Sublime Text 4 (build 4107 or later).
- `fission_cli`, the Fission command line:
  - macOS and Linux: `brew install fission-systems/tap/fission-cli`
  - Windows: `scoop bucket add fission https://github.com/fission-systems/scoop-bucket`, then `scoop install fission/fission-cli`
  - Any platform: the archive for your platform from the [latest release](https://github.com/fission-systems/Fission/releases/latest).

  Check that `fission_cli --version` works in a terminal. Sublime Text started from the Dock or the Start menu may not see your shell's `PATH`, so the package also looks in the usual install directories (Homebrew, `~/.local/bin`, mise and Scoop shims). If it still cannot find `fission_cli`, set the full path in the settings.

## Commands

All commands are in the command palette. The package adds no key bindings and no context menu entries.

| Command | What it does |
|---|---|
| **Fission: Open Binary…** | Choose a binary, then a function, and open the function decompiled to C. |
| **Fission: Decompile Function** | Pick another function of the same binary and decompile it. |
| **Fission: Disassemble Function** | Pick a function and open its disassembly. |
| **Fission: Binary Info** | Format, architecture, entry point, image base and function, import and export counts. |
| **Fission: Strings** | Printable strings with their addresses and sections. |
| **Preferences: Fission Settings** | Open the settings (also under Preferences > Package Settings > Fission). |

Each window remembers its binary; **Fission: Open Binary…** chooses another. Results open in read-only scratch tabs, so closing them never asks to save. Decompiled code is Fission's reconstruction, not the original source: check what matters against the disassembly.

If you want a key binding, add one to your own key bindings file, for example:

```json
{ "keys": ["ctrl+alt+d"], "command": "fission_decompile_function" }
```

## Settings

| Key | Default | Meaning |
|---|---|---|
| `fission_cli` | `""` | Full path to `fission_cli`. Empty: search `PATH`, then the usual install directories. |
| `timeout` | `120` | Seconds before a `fission_cli` call is stopped. |
| `strings_min_len` | `6` | Shortest string **Fission: Strings** lists. |

## Development

The package is developed in [`fission-systems/fission-integrations`](https://github.com/fission-systems/fission-integrations) (`integrations/sublime`) and published from [`fission-systems/sublime-fission`](https://github.com/fission-systems/sublime-fission), which mirrors that folder and tags each version for Package Control. Open issues and pull requests in `fission-integrations`.

## License

Apache-2.0
