"""Fission for Sublime Text.

Pick an ELF, PE or Mach-O binary, pick one of its functions, and read the
function decompiled to C (or disassembled) in a new tab. Everything is done by
the separately installed `fission_cli`; this plugin only runs it and shows its
output. Code from the binary is never run.
"""

import json
import os
import shutil
import subprocess
import threading

import sublime
import sublime_plugin

__version__ = "0.1.0"

SETTINGS = "Fission.sublime-settings"
C_SYNTAX = "Packages/C++/C.sublime-syntax"
BINARY_KEY = "fission.binary"

# Sublime Text is often started from the Dock or Explorer, with a PATH that
# lacks the directories package managers install into.
FALLBACK_DIRS = (
    "/opt/homebrew/bin",
    "/usr/local/bin",
    "/home/linuxbrew/.linuxbrew/bin",
    "~/.local/bin",
    "~/.local/share/mise/shims",
    "~/scoop/shims",
)


class FissionError(Exception):
    pass


def find_cli(configured, path_env, windows):
    """The fission_cli to run, or None.

    A configured path is used as given (no search). Otherwise PATH is searched,
    then FALLBACK_DIRS.
    """
    if configured:
        path = os.path.expanduser(os.path.expandvars(configured))
        return path if os.path.isfile(path) else None
    exe = "fission_cli.exe" if windows else "fission_cli"
    found = shutil.which(exe, path=path_env)
    if found:
        return found
    for directory in FALLBACK_DIRS:
        candidate = os.path.join(os.path.expanduser(directory), exe)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def run_cli(cli, args, timeout):
    """Run fission_cli and return its stdout; raise FissionError on failure."""
    kwargs = {}
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        kwargs["startupinfo"] = startupinfo
    try:
        proc = subprocess.run(
            [cli] + list(args),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            **kwargs
        )
    except subprocess.TimeoutExpired:
        raise FissionError("fission_cli did not finish in {} seconds (setting: timeout).".format(timeout))
    except OSError as err:
        raise FissionError("Could not run {}: {}".format(cli, err))
    stdout = proc.stdout.decode("utf-8", "replace")
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", "replace").strip()
        message = last_lines(stderr) or "fission_cli exited with status {}.".format(proc.returncode)
        raise FissionError(message)
    return stdout


def last_lines(text, count=8):
    lines = [line for line in text.splitlines() if line.strip()]
    return "\n".join(lines[-count:])


def code_functions(listing):
    """The functions of `fission_cli list --json` that can be decompiled."""
    return [
        f for f in listing
        if f.get("kind") == "code" and not f.get("is_import") and f.get("address")
    ]


def describe_function(function):
    """(name, address, details) for a function picker row."""
    details = []
    if function.get("size"):
        details.append("{} bytes".format(function["size"]))
    if function.get("is_export"):
        details.append("export")
    if function.get("origin"):
        details.append(function["origin"])
    return function.get("name") or function["address"], function["address"], " · ".join(details)


def decompiled_code(results):
    """C code from `fission_cli decomp --json`; raise FissionError if it failed."""
    if not results:
        raise FissionError("fission_cli returned no function.")
    result = results[0]
    if result.get("error") or not result.get("code"):
        raise FissionError(result.get("error") or "fission_cli returned no code.")
    return result["code"]


def format_info(info):
    """`fission_cli info --json` as aligned `key: value` lines."""
    width = max((len(key) for key in info), default=0)
    return "\n".join("{}  {}".format((key + ":").ljust(width + 1), value) for key, value in info.items()) + "\n"


def settings():
    return sublime.load_settings(SETTINGS)


def cli_or_report():
    cli = find_cli(settings().get("fission_cli", ""), os.environ.get("PATH"), sublime.platform() == "windows")
    if cli is None:
        sublime.error_message(
            "Fission: fission_cli was not found.\n\n"
            "Install it (for example `brew install fission-systems/tap/fission-cli`) "
            "or set its full path in Preferences > Package Settings > Fission > Settings."
        )
    return cli


def run_async(window, status, work, done):
    """Run work() off the UI thread; call done(result) on it, or report the error."""
    cli = cli_or_report()
    if cli is None:
        return
    timeout = settings().get("timeout", 120)
    window.status_message("Fission: {}…".format(status))

    def worker():
        try:
            result = work(cli, timeout)
        except FissionError as err:
            message = str(err)
            sublime.set_timeout(lambda: sublime.error_message("Fission: {}".format(message)), 0)
            return
        sublime.set_timeout(lambda: done(result), 0)

    threading.Thread(target=worker, daemon=True).start()


def show_text(window, title, text, syntax=None):
    view = window.new_file()
    view.set_name(title)
    view.set_scratch(True)
    if syntax:
        view.assign_syntax(syntax)
    view.run_command("append", {"characters": text})
    view.set_read_only(True)
    view.run_command("move_to", {"to": "bof"})
    return view


def with_binary(window, then, choose=False):
    """Call then(path) with the window's binary, asking for one when needed."""
    current = window.settings().get(BINARY_KEY)
    if current and os.path.isfile(current) and not choose:
        then(current)
        return

    def chosen(path):
        if path:
            window.settings().set(BINARY_KEY, path)
            then(path)

    directory = os.path.dirname(current) if current else None
    sublime.open_dialog(chosen, directory=directory)


def pick_function(window, binary, then):
    """List the binary's functions and call then(function) with the one picked."""

    def work(cli, timeout):
        listing = json.loads(run_cli(cli, ["list", binary, "--json"], timeout))
        return code_functions(listing)

    def done(functions):
        if not functions:
            sublime.error_message("Fission: no functions found in {}.".format(binary))
            return
        items = []
        for function in functions:
            name, address, details = describe_function(function)
            items.append(sublime.QuickPanelItem(name, details, annotation=address))
        window.show_quick_panel(
            items,
            lambda index: index >= 0 and then(functions[index]),
            placeholder="Function in {}".format(os.path.basename(binary)),
        )

    run_async(window, "listing functions in {}".format(os.path.basename(binary)), work, done)


class FissionOpenBinaryCommand(sublime_plugin.WindowCommand):
    """Choose a binary, then a function to decompile."""

    def run(self):
        with_binary(self.window, lambda path: decompile(self.window, path), choose=True)


class FissionDecompileFunctionCommand(sublime_plugin.WindowCommand):
    """Decompile a function of the window's binary to C."""

    def run(self):
        with_binary(self.window, lambda path: decompile(self.window, path))


class FissionDisassembleFunctionCommand(sublime_plugin.WindowCommand):
    """Disassemble a function of the window's binary."""

    def run(self):
        with_binary(self.window, lambda path: disassemble(self.window, path))


class FissionBinaryInfoCommand(sublime_plugin.WindowCommand):
    """Format, architecture, entry point and counts of the window's binary."""

    def run(self):
        with_binary(self.window, lambda path: binary_info(self.window, path))


class FissionStringsCommand(sublime_plugin.WindowCommand):
    """Printable strings of the window's binary with their addresses."""

    def run(self):
        with_binary(self.window, lambda path: binary_strings(self.window, path))


def decompile(window, binary):
    def picked(function):
        address = function["address"]

        def work(cli, timeout):
            return decompiled_code(json.loads(run_cli(cli, ["decomp", binary, "--addr", address, "--json"], timeout)))

        def done(code):
            title = "{} @ {} - {}".format(function.get("name") or address, address, os.path.basename(binary))
            show_text(window, title, code, C_SYNTAX)

        run_async(window, "decompiling {}".format(address), work, done)

    pick_function(window, binary, picked)


def disassemble(window, binary):
    def picked(function):
        address = function["address"]

        def work(cli, timeout):
            return run_cli(cli, ["disasm", binary, "--addr", address, "--function"], timeout)

        def done(text):
            title = "{} @ {} (disassembly) - {}".format(function.get("name") or address, address, os.path.basename(binary))
            show_text(window, title, text)

        run_async(window, "disassembling {}".format(address), work, done)

    pick_function(window, binary, picked)


def binary_info(window, binary):
    def work(cli, timeout):
        return format_info(json.loads(run_cli(cli, ["info", binary, "--json"], timeout)))

    run_async(window, "reading {}".format(os.path.basename(binary)), work,
              lambda text: show_text(window, "Info - {}".format(os.path.basename(binary)), text))


def binary_strings(window, binary):
    min_len = str(settings().get("strings_min_len", 6))

    def work(cli, timeout):
        return run_cli(cli, ["strings", binary, "--min-len", min_len], timeout)

    run_async(window, "extracting strings from {}".format(os.path.basename(binary)), work,
              lambda text: show_text(window, "Strings - {}".format(os.path.basename(binary)), text))
