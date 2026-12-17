"""Launcher of the MCP servers (ML-02…ML-05, GF-01 command part).

Standard library only, plus ``home``, ``registry``, ``graph`` and ``mcp.project``: it runs
under a system Python without packages (``uv run --no-project``). It never
installs anything, never reads secrets and never falls back to a Python or a
``graphify-mcp`` found on the PATH (DEC-11, BUG-34). Standard output belongs to
the MCP protocol: every message of the launcher goes to standard error and to
``logs/mcp-<name>.log``.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Sequence

from limet2 import graph as graph_mod
from limet2 import home as home_mod
from limet2 import registry
from limet2.mcp import project as project_mod

SERVERS = ("cerebro", "db", "graphify")
PYTHON_VERSION = "3.12"
LOG_MAX_BYTES = 1_000_000
PREFIX = "LIMET2-Copilot:"
REMOVED_VARIABLES = frozenset({"PYTHONHOME", "VIRTUAL_ENV"})


class LauncherError(Exception):
    """The server cannot start; ``code`` is the exit code of the launcher."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def is_windows() -> bool:
    return os.name == "nt"


def setup_command(plugin_root: Path, *options: str) -> str:
    parts = ["uv run --no-project --no-config --managed-python --python", PYTHON_VERSION]
    parts.append(f'"{plugin_root / "scripts" / "setup.py"}"')
    return " ".join([*parts, *options])


def venv_python(paths: home_mod.HomePaths) -> Path:
    return paths.venv / "Scripts" / "python.exe" if is_windows() else paths.venv / "bin" / "python"


def venv_graphify(paths: home_mod.HomePaths) -> Path:
    return paths.venv / "Scripts" / "graphify-mcp.exe" if is_windows() else paths.venv / "bin" / "graphify-mcp"


def graph_file(project_root: Path) -> Path:
    return graph_mod.graph_json(project_root)


def check_env(paths: home_mod.HomePaths, plugin_root: Path) -> None:
    """Raise LauncherError(1) unless the venv exists and matches the plugin's uv.lock (ML-03)."""
    not_installed = LauncherError(
        1, f"{PREFIX} ambiente non installato. Esegui il setup: {setup_command(plugin_root)}"
    )
    if not paths.venv.is_dir() or not paths.venv_marker.is_file():
        raise not_installed
    try:
        marker = json.loads(paths.venv_marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise not_installed from None
    if not isinstance(marker, dict) or not isinstance(marker.get("uv_lock_sha256"), str):
        raise not_installed
    try:
        fingerprint = hashlib.sha256((plugin_root / "uv.lock").read_bytes()).hexdigest()
    except OSError as e:
        raise LauncherError(1, f"{PREFIX} uv.lock del plugin non leggibile ({e}): reinstalla il plugin") from e
    if marker["uv_lock_sha256"] != fingerprint:
        raise LauncherError(
            1,
            f"{PREFIX} ambiente non allineato alla versione del plugin: "
            f"esegui setup.py --sync: {setup_command(plugin_root, '--sync')}",
        )


def build_env(environ: Mapping[str, str], plugin_root: Path) -> dict[str, str]:
    """Environment of the child process (ML-04): clean Python variables, the rest kept."""
    env = {k: v for k, v in environ.items() if k.upper() not in REMOVED_VARIABLES}
    env.update(
        PYTHONPATH=str(plugin_root / "lib"),
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        PYTHONIOENCODING="utf-8",
        LIMET2_PLUGIN_ROOT=str(plugin_root),
    )
    return env


def _require(path: Path, plugin_root: Path) -> Path:
    if not path.is_file():
        raise LauncherError(
            1, f"{PREFIX} programma del venv mancante: {path}. Ripara con: {setup_command(plugin_root, '--repair')}"
        )
    return path


def build_command(
    name: str, paths: home_mod.HomePaths, plugin_root: Path, project_root: Path | None = None
) -> list[str]:
    """Command of a server, always from the plugin venv (ML-05, GF-01)."""
    python = _require(venv_python(paths), plugin_root)
    if name in ("cerebro", "db"):
        return [str(python), "-m", f"limet2.mcp.{name}"]
    if name == "graphify":
        if project_root is not None and graph_file(project_root).is_file():
            return [str(_require(venv_graphify(paths), plugin_root)), "--graph", str(graph_file(project_root))]
        return [str(python), "-m", "limet2.mcp.graphify"]
    raise LauncherError(2, f"{PREFIX} server MCP sconosciuto: {name!r}")


class _Log:
    """Best-effort log ``logs/mcp-<name>.log``: only if ``logs/`` exists, rotated at 1 MB."""

    def __init__(self, paths: home_mod.HomePaths, name: str) -> None:
        self.file = paths.logs / f"mcp-{name}.log"

    def write(self, level: str, message: str) -> None:
        try:
            if not self.file.parent.is_dir():
                return
            if self.file.exists() and self.file.stat().st_size > LOG_MAX_BYTES:
                os.replace(self.file, self.file.with_name(self.file.name + ".1"))
            stamp = datetime.now().astimezone().isoformat(timespec="seconds")
            with self.file.open("a", encoding="utf-8") as f:
                f.write(f"{stamp} {level} launcher {message}\n")
        except OSError:
            pass


def _say(log: _Log | None, message: str, level: str = "ERROR") -> None:
    print(message, file=sys.stderr, flush=True)
    if log is not None:
        log.write(level, message)


def run(cmd: Sequence[str], env: Mapping[str, str]) -> int:
    """POSIX: the server replaces the launcher. Windows: wait for the child, return its exit code."""
    if not is_windows():
        os.execve(cmd[0], list(cmd), dict(env))
    child = subprocess.Popen(list(cmd), env=dict(env))
    try:
        return child.wait()
    except KeyboardInterrupt:
        child.terminate()
        try:
            return child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            return child.wait()


def _graphify_project(paths: home_mod.HomePaths, log: _Log) -> Path | None:
    """Root of the current project for ``graphify``; ``None`` (with the reason in the log) if unknown."""
    try:
        projects = registry.load(paths.home)
        slug = project_mod.resolve(projects, None, os.environ, os.getcwd())
        root = Path(projects[slug]["root"])
    except (project_mod.ProjectError, registry.RegistryError, KeyError) as e:
        log.write("WARNING", f"progetto non risolto per graphify: {e}")
        return None
    if not graph_file(root).is_file():
        log.write(
            "WARNING",
            f"grafo assente per {slug}: nessun tool finché non esiste; "
            "dopo l'estrazione riconnetti il server (/mcp) o riavvia la sessione",
        )
    return root


def main(
    argv: Sequence[str],
    *,
    plugin_root: Path | None = None,
    commands: Mapping[str, Sequence[str]] | None = None,
    runner: Callable[[Sequence[str], Mapping[str, str]], int] | None = None,
) -> int:
    """Entry point of ``mcp/launch.py <name>``. ``commands`` and ``runner`` are for tests."""
    plugin_root = Path(plugin_root) if plugin_root else home_mod.PLUGIN_DIR
    name = argv[1] if len(argv) > 1 else ""
    if name not in SERVERS:
        _say(None, f"{PREFIX} server MCP sconosciuto: {name!r}. Nomi ammessi: {', '.join(SERVERS)}")
        return 2
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        _say(None, f"{PREFIX} {e}")
        return 2
    paths = home_mod.paths(home)
    log = _Log(paths, name)
    try:
        check_env(paths, plugin_root)
        if commands is not None and name in commands:
            cmd = list(commands[name])
        else:
            project_root = _graphify_project(paths, log) if name == "graphify" else None
            cmd = build_command(name, paths, plugin_root, project_root)
    except LauncherError as e:
        _say(log, e.message)
        return e.code
    log.write("INFO", f"avvio del server {name}")
    try:
        return (runner or run)(cmd, build_env(os.environ, plugin_root))
    except OSError as e:
        _say(log, f"{PREFIX} impossibile avviare il server {name}: {e}")
        return 1


def script_main(
    module: str,
    args: Sequence[str],
    *,
    plugin_root: Path | None = None,
    runner: Callable[[Sequence[str], Mapping[str, str]], int] | None = None,
) -> int:
    """Run ``python -m <module> <args>`` with the plugin venv (PR-09): same checks as a server (ML-03).

    The working directory and the terminal are the user's: the child inherits them.
    """
    plugin_root = Path(plugin_root) if plugin_root else home_mod.PLUGIN_DIR
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        _say(None, f"{PREFIX} {e}")
        return 2
    paths = home_mod.paths(home)
    try:
        check_env(paths, plugin_root)
        python = _require(venv_python(paths), plugin_root)
    except LauncherError as e:
        _say(None, e.message)
        return e.code
    try:
        return (runner or run)([str(python), "-m", module, *args], build_env(os.environ, plugin_root))
    except OSError as e:
        _say(None, f"{PREFIX} impossibile avviare {module}: {e}")
        return 1
