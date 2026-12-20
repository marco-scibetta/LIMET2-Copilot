"""Command line of the LIMET cycle tools (CL-01; RF-31).

``scripts/limet.py`` is a thin trampoline over :func:`trampoline`. Commands that need only the
standard library (``run-tests``, ``status``, ``pr``, ``instructions``) run in the trampoline itself; the others
run with the plugin virtual environment (``python -m limet2.cli <command>``).

Exit codes: 0 success, 1 negative outcome of the command, 2 wrong usage or missing environment.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Callable, Sequence

from limet2 import cycle, instructions, launcher, pr, registry, runtests, status
from limet2 import home as home_mod
from limet2.mcp import project as project_mod

EXIT_OK = 0
EXIT_USAGE = 2
MODULE = "limet2.cli"
LOCAL_COMMANDS = ("run-tests", "status", "pr", "instructions", "playground")
VENV_COMMANDS = ("doctor", "init", "reindex", "graphify", "ollama-pull", "dashboard", "vcs")
COMMANDS = LOCAL_COMMANDS + VENV_COMMANDS
USAGE = "usage: limet.py <command> [options]\ncommands: " + ", ".join(COMMANDS)


def _usage_error(message: str) -> int:
    print(f"limet.py: {message}\n{USAGE}", file=sys.stderr)
    return EXIT_USAGE


def split_project(args: Sequence[str]) -> tuple[str | None, list[str]]:
    """Take ``--project <slug>`` (or ``--project=<slug>``) out of the options before any ``--``."""
    rest: list[str] = []
    slug: str | None = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            rest.extend(args[i:])
            break
        if arg == "--project":
            if i + 1 >= len(args):
                raise ValueError("--project needs a slug")
            slug = args[i + 1]
            i += 2
            continue
        if arg.startswith("--project="):
            slug = arg.split("=", 1)[1]
            i += 1
            continue
        rest.append(arg)
        i += 1
    return slug, rest


def resolve_root(slug: str | None, cwd: Path) -> Path:
    """Project folder: the registered root of ``slug``, else the closest folder with ``limet/``."""
    if slug is None:
        return cycle.find_project_root(cwd)
    try:
        projects = registry.load(home_mod.resolve())
        chosen = project_mod.resolve(projects, slug, os.environ, cwd)
    except (home_mod.HomeError, registry.RegistryError, project_mod.ProjectError) as e:
        raise ValueError(str(e)) from e
    return Path(projects[chosen]["root"])


def _with_root(handler: Callable[[list[str], Path], int]) -> Callable[[list[str], Path], int]:
    def wrapped(args: list[str], cwd: Path) -> int:
        try:
            slug, rest = split_project(args)
            root = resolve_root(slug, cwd)
        except ValueError as e:
            return _usage_error(str(e))
        return handler(rest, root)

    return wrapped


def _status(args: list[str], root: Path) -> int:
    as_json = "--json" in args
    unknown = [a for a in args if a != "--json"]
    if unknown:
        return _usage_error(f"status: unknown option {unknown[0]}")
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        return _usage_error(str(e))
    report = status.collect(root, home)
    print(json.dumps(report, indent=2) if as_json else status.render(report))
    return EXIT_OK


def _run_tests(args: list[str], root: Path) -> int:
    return runtests.main(args, cwd=root)


def _pr(args: list[str], root: Path) -> int:
    return pr.main(args, cwd=root)


def _doctor(args: list[str], cwd: Path) -> int:
    from limet2 import doctor

    return doctor.main(args, cwd=cwd)


def _instructions(args: list[str], cwd: Path) -> int:
    try:
        slug, rest = split_project(args)
        projects = registry.load(home_mod.resolve())
        chosen = project_mod.resolve(projects, slug, os.environ, cwd)
    except (ValueError, home_mod.HomeError, registry.RegistryError, project_mod.ProjectError) as e:
        return _usage_error(str(e))
    return instructions.main(rest, Path(projects[chosen]["root"]), chosen)


def _dashboard(args: list[str], cwd: Path) -> int:
    from limet2 import launch

    return launch.main(args, cwd)


def _vcs(args: list[str], cwd: Path) -> int:
    from limet2.vcs import ops

    return ops.main(args, cwd)


def _playground(args: list[str], cwd: Path) -> int:
    from limet2 import playground

    return playground.cli_main(args, cwd)


def _job_command(name: str) -> Callable[[list[str], Path], int]:
    def run(args: list[str], cwd: Path) -> int:
        from limet2 import jobcmds

        return jobcmds.main([name, *args], cwd)

    return run


HANDLERS: dict[str, Callable[[list[str], Path], int]] = {
    "status": _with_root(_status),
    "run-tests": _with_root(_run_tests),
    "pr": _with_root(_pr),
    "instructions": _instructions,
    "doctor": _doctor,
    "init": _job_command("init"),
    "reindex": _job_command("reindex"),
    "graphify": _job_command("graphify"),
    "ollama-pull": _job_command("ollama-pull"),
    "dashboard": _dashboard,
    "vcs": _vcs,
    "playground": _playground,
}


def main(argv: Sequence[str], cwd: Path | None = None) -> int:
    """Run a command in this process."""
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr if not argv else sys.stdout)
        return EXIT_USAGE if not argv else EXIT_OK
    if argv[0] not in HANDLERS:
        return _usage_error(f"unknown command {argv[0]!r}")
    return HANDLERS[argv[0]](list(argv[1:]), Path(cwd or os.getcwd()))


def run_in_venv(
    command: str,
    args: Sequence[str],
    plugin_root: Path | None = None,
    runner: Callable[..., int] | None = None,
) -> int:
    """Run ``python -m limet2.cli <command>`` with the plugin venv; a missing environment is exit 2."""
    plugin_root = Path(plugin_root) if plugin_root else home_mod.PLUGIN_DIR
    try:
        paths = home_mod.paths(home_mod.resolve())
        launcher.check_env(paths, plugin_root)
        python = launcher._require(launcher.venv_python(paths), plugin_root)
    except home_mod.HomeError as e:
        print(f"{launcher.PREFIX} {e}", file=sys.stderr)
        return EXIT_USAGE
    except launcher.LauncherError as e:
        print(e.message, file=sys.stderr)
        return EXIT_USAGE
    cmd = [str(python), "-m", MODULE, command, *args]
    try:
        return (runner or launcher.run)(cmd, launcher.build_env(os.environ, plugin_root))
    except OSError as e:
        print(f"{launcher.PREFIX} impossibile avviare {MODULE}: {e}", file=sys.stderr)
        return EXIT_USAGE


def trampoline(argv: Sequence[str], plugin_root: Path | None = None) -> int:
    """Entry of ``scripts/limet.py``: standard-library commands here, the rest in the venv."""
    if argv and argv[0] in VENV_COMMANDS:
        return run_in_venv(argv[0], argv[1:], plugin_root)
    return main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
