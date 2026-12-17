"""Resolve which registered project an MCP server refers to (ML-06).

Standard library only: it must work outside the plugin venv (no yaml, no
config, no secrets). The environment and the process cwd are parameters so
tests never depend on the real ones.

Order: explicit ``project`` slug, then the folder named by
``COPILOT_SESSION_CWD``, then ``COPILOT_PROJECT_DIR``, then the process cwd.
Only the first folder that is set is used: a session folder that matches no
project is an error, never a reason to guess another project (BUG-33).
Under Copilot CLI the cwd of an MCP server is the plugin folder (probe T17),
so the last step matters only for ``scripts/cerebro.py`` and tests.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping

FOLDER_VARIABLES = ("COPILOT_SESSION_CWD", "COPILOT_PROJECT_DIR")
NO_PROJECT = "nessun progetto registrato: registrane uno con `scripts/cerebro.py projects add`"


class ProjectError(Exception):
    """No project can be chosen; the message lists the registered slugs."""


def candidates(environ: Mapping[str, str], cwd: str | os.PathLike[str]) -> list[Path]:
    """Folders that may name the project, by priority. Empty variables are ignored."""
    folders = [environ.get(name, "").strip() for name in FOLDER_VARIABLES]
    folders.append(os.fspath(cwd))
    return [Path(folder) for folder in folders if folder]


def _parts(folder: str | os.PathLike[str]) -> tuple[str, ...]:
    return Path(os.path.normcase(os.path.abspath(folder))).parts


def _slugs_text(projects: Mapping[str, Any]) -> str:
    return ", ".join(sorted(projects)) if projects else "nessuno"


def resolve(
    projects: Mapping[str, Mapping[str, Any]],
    explicit: str | None,
    environ: Mapping[str, str],
    cwd: str | os.PathLike[str],
) -> str:
    """Return the slug of the project; raise ProjectError if none or more than one fits."""
    explicit = (explicit or "").strip()
    if explicit:
        if explicit not in projects:
            raise ProjectError(
                f"progetto sconosciuto: {explicit}. Progetti registrati: {_slugs_text(projects)}"
            )
        return explicit
    if not projects:
        raise ProjectError(NO_PROJECT)

    folder = candidates(environ, cwd)[0]
    target = _parts(folder)
    best_len = -1
    best: list[str] = []
    for slug, entry in projects.items():
        root = entry.get("root")
        if not isinstance(root, str) or not root:
            continue
        root_parts = _parts(root)
        if target[: len(root_parts)] != root_parts:
            continue
        if len(root_parts) > best_len:
            best_len, best = len(root_parts), [slug]
        elif len(root_parts) == best_len:
            best.append(slug)
    if not best:
        raise ProjectError(
            f"nessun progetto registrato per {folder}. Progetti registrati: {_slugs_text(projects)}. "
            "Passa il parametro `project` con lo slug"
        )
    if len(best) > 1:
        raise ProjectError(
            f"più progetti hanno la stessa root per {folder}: {', '.join(sorted(best))}. "
            "Passa il parametro `project` con lo slug"
        )
    return best[0]
