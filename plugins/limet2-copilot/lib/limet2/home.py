"""Resolution and layout of LIMET2_HOME, the folder that holds all user state (CD-01, CD-02).

Standard library only: setup.py, the hooks and the launchers import this module
before any virtual environment exists.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ENV_VAR = "LIMET2_HOME"
DEFAULT_DIRNAME = ".limet2-copilot"

# lib/limet2/home.py -> the plugin folder is two levels above the package.
PLUGIN_DIR = Path(__file__).resolve().parents[2]


class HomeError(Exception):
    """LIMET2_HOME is not usable."""


@dataclass(frozen=True)
class HomePaths:
    """Every path of the LIMET2_HOME layout (TECN section 9.7)."""

    home: Path
    config: Path
    secrets: Path
    projects: Path
    setup_lock: Path
    venv: Path
    venv_marker: Path
    qdrant: Path
    qdrant_config: Path
    qdrant_storage: Path
    qdrant_snapshots: Path
    qdrant_pid: Path
    cache: Path
    cache_manifests: Path
    cache_graphify: Path
    cache_hooks: Path
    assets: Path
    jobs: Path
    backups: Path
    logs: Path

    def qdrant_version_dir(self, version: str) -> Path:
        return self.qdrant / version

    def directories(self) -> tuple[Path, ...]:
        """Folders created by setup step S2."""
        return (self.venv, self.qdrant, self.cache, self.assets, self.jobs, self.backups, self.logs)


def _is_inside(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def resolve() -> Path:
    """Return the absolute LIMET2_HOME.

    Order: the LIMET2_HOME variable (if set and not blank, ``~`` expanded), then
    ``~/.limet2-copilot``. No .env file and no other variable is consulted.
    A relative path or a path inside the plugin folder raises HomeError.
    """
    valore = os.environ.get(ENV_VAR, "").strip()
    try:
        if valore:
            home = Path(valore).expanduser()
        else:
            home = Path.home() / DEFAULT_DIRNAME
    except RuntimeError as e:
        raise HomeError(f"cartella dell'utente non determinabile: {e}") from e

    if not home.is_absolute():
        raise HomeError(
            f"percorso relativo non ammesso: {ENV_VAR}={valore!r}. "
            "Usa un percorso assoluto: hook e server MCP partono da cartelle diverse"
        )
    home = Path(os.path.normpath(home))
    if _is_inside(home.resolve(), PLUGIN_DIR):
        raise HomeError(
            f"{home} sta dentro la cartella del plugin ({PLUGIN_DIR}): "
            "lo stato non può stare nel plugin (RF-16)"
        )
    return home


def paths(home: Path) -> HomePaths:
    """Return every path of the layout under ``home``."""
    home = Path(home)
    qdrant = home / "qdrant"
    cache = home / "cache"
    venv = home / "venv"
    return HomePaths(
        home=home,
        config=home / "config.yaml",
        secrets=home / "secrets.yaml",
        projects=home / "projects.json",
        setup_lock=home / "setup.lock",
        venv=venv,
        venv_marker=venv / ".limet2-env.json",
        qdrant=qdrant,
        qdrant_config=qdrant / "config.yaml",
        qdrant_storage=qdrant / "storage",
        qdrant_snapshots=qdrant / "snapshots",
        qdrant_pid=qdrant / "qdrant.pid",
        cache=cache,
        cache_manifests=cache / "manifests",
        cache_graphify=cache / "graphify",
        cache_hooks=cache / "hooks",
        assets=home / "assets",
        jobs=home / "jobs",
        backups=home / "backups",
        logs=home / "logs",
    )


def ensure_dirs(p: HomePaths) -> None:
    """Create LIMET2_HOME and the S2 folders; safe to repeat."""
    p.home.mkdir(parents=True, exist_ok=True)
    for cartella in p.directories():
        cartella.mkdir(exist_ok=True)
