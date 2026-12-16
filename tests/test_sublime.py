"""Checks the Sublime Text package (integrations/sublime) outside Sublime Text.

Sublime's API exists only inside its plugin host, so `sublime` and
`sublime_plugin` are stubbed; what is tested is the part that talks to
fission_cli (finding it, running it, reading its JSON) and that every command
the palette and menu name exists. The CLI checks run the fission_cli on PATH
(or $FISSION_CLI) against this Python interpreter's own executable, a small
binary in the host's native format (ELF, PE or Mach-O).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "integrations" / "sublime"
CLI = os.environ.get("FISSION_CLI") or shutil.which("fission_cli")


def load_plugin():
    sublime = types.ModuleType("sublime")
    sublime_plugin = types.ModuleType("sublime_plugin")
    sublime_plugin.WindowCommand = type("WindowCommand", (), {})
    sys.modules["sublime"] = sublime
    sys.modules["sublime_plugin"] = sublime_plugin
    sys.path.insert(0, str(PACKAGE))
    try:
        import fission
    finally:
        sys.path.remove(str(PACKAGE))
    return fission


fission = load_plugin()


def sublime_json(path: Path):
    """Sublime's JSON: // comments and trailing commas allowed."""
    text = re.sub(r'^\s*//.*$', "", path.read_text(encoding="utf-8"), flags=re.M)
    text = re.sub(r",(\s*[\]}])", r"\1", text)
    return json.loads(text)


def menu_commands(items):
    for item in items:
        if "command" in item:
            yield item["command"]
        yield from menu_commands(item.get("children", []))


def command_name(cls_name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", cls_name[: -len("Command")]).lower()


class PackageFiles(unittest.TestCase):
    def test_palette_and_menu_name_existing_commands(self):
        defined = {command_name(name) for name in dir(fission) if name.startswith("Fission") and name.endswith("Command")}
        self.assertEqual(defined, {"fission_open_binary", "fission_decompile_function",
                                   "fission_disassemble_function", "fission_binary_info", "fission_strings"})
        palette = [entry["command"] for entry in sublime_json(PACKAGE / "Default.sublime-commands")]
        menu = list(menu_commands(sublime_json(PACKAGE / "Main.sublime-menu")))
        builtin = {"edit_settings"}
        for command in palette + menu:
            self.assertIn(command, defined | builtin)
        self.assertEqual(set(palette) - builtin, defined, "every command is in the palette")

    def test_settings_paths_name_the_package(self):
        settings = sublime_json(PACKAGE / "Fission.sublime-settings")
        self.assertEqual(set(settings), {"fission_cli", "timeout", "strings_min_len"})
        for entry in sublime_json(PACKAGE / "Default.sublime-commands"):
            if entry["command"] == "edit_settings":
                self.assertEqual(entry["args"]["base_file"], "${packages}/Fission/Fission.sublime-settings")

    def test_no_key_bindings_or_context_menus(self):
        names = {p.name for p in PACKAGE.iterdir()}
        self.assertFalse({n for n in names if n.endswith(".sublime-keymap") or n.startswith("Context.")}, names)

    def test_version_is_semver(self):
        self.assertRegex(fission.__version__, r"^\d+\.\d+\.\d+$")


class FindCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def make_exe(self, name: str) -> str:
        path = os.path.join(self.tmp.name, name)
        Path(path).write_text("")
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
        return path

    def test_configured_path_is_used_without_search(self):
        exe = self.make_exe("my_fission")
        self.assertEqual(fission.find_cli(exe, "", False), exe)
        self.assertIsNone(fission.find_cli(exe + ".missing", self.tmp.name, False))

    def test_path_search_uses_the_platform_name(self):
        # Windows finds executables by PATHEXT, so each host checks its own name.
        windows = os.name == "nt"
        exe = self.make_exe("fission_cli.exe" if windows else "fission_cli")
        found = fission.find_cli("", self.tmp.name, windows)
        self.assertEqual(os.path.normcase(found or ""), os.path.normcase(exe))


class ReadOutput(unittest.TestCase):
    def test_code_functions_drop_imports_and_data(self):
        listing = [
            {"address": "0x10", "kind": "code", "is_import": False, "name": "main"},
            {"address": "0x20", "kind": "code", "is_import": True, "name": "puts"},
            {"address": "0x30", "kind": "data", "is_import": False, "name": "table"},
        ]
        self.assertEqual([f["name"] for f in fission.code_functions(listing)], ["main"])

    def test_failed_decompilation_is_an_error(self):
        with self.assertRaisesRegex(fission.FissionError, "unable to read"):
            fission.decompiled_code([{"address": "0x1", "error": "unable to read bytes at 0x1"}])
        with self.assertRaises(fission.FissionError):
            fission.decompiled_code([])
        self.assertEqual(fission.decompiled_code([{"code": "int f(void) {}"}]), "int f(void) {}")

    def test_format_info_aligns_keys(self):
        self.assertEqual(fission.format_info({"arch": "x86", "functions": 3}),
                         "arch:       x86\nfunctions:  3\n")


@unittest.skipUnless(CLI, "fission_cli is not on PATH and FISSION_CLI is not set")
class AgainstCli(unittest.TestCase):
    binary = os.path.realpath(sys.executable)

    def run_cli(self, *args):
        return fission.run_cli(CLI, list(args), 300)

    def test_list_decompile_and_disassemble_a_real_binary(self):
        functions = fission.code_functions(json.loads(self.run_cli("list", self.binary, "--json")))
        self.assertTrue(functions, "no code functions in " + self.binary)
        name, address, _ = fission.describe_function(functions[0])
        self.assertTrue(address.startswith("0x"))
        errors = []
        for function in functions[:10]:
            try:
                results = json.loads(self.run_cli("decomp", self.binary, "--addr", function["address"], "--json"))
                code = fission.decompiled_code(results)
            except fission.FissionError as err:
                errors.append(str(err))
                continue
            self.assertIn("{", code)
            break
        else:
            self.fail("none of the first 10 functions decompiled: " + "; ".join(errors))
        text = self.run_cli("disasm", self.binary, "--addr", function["address"], "--function")
        self.assertIn(function["address"].lower()[2:], text.lower())
        self.assertNotIn("\x1b[", text)

    def test_info_and_strings(self):
        info = json.loads(self.run_cli("info", self.binary, "--json"))
        self.assertIn("format", info)
        self.assertIn("format:", fission.format_info(info))
        self.assertNotIn("\x1b[", self.run_cli("strings", self.binary, "--min-len", "6"))

    def test_failure_reports_the_cli_message(self):
        with self.assertRaisesRegex(fission.FissionError, "does not exist"):
            self.run_cli("info", os.path.join(tempfile.gettempdir(), "no-such-binary-for-fission"), "--json")


if __name__ == "__main__":
    unittest.main()
