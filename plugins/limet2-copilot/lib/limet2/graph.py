"""Per-project Graphify marker (GF-02): which Graphify version produced the graph of a project.

Standard library only, plus ``home`` and ``fsutil``. The extraction itself belongs to change 0005; this
module only keeps the marker ``cache/graphify/<slug>.json`` and tells when the graph must be extracted again.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from limet2 import fsutil, home as home_mod

SLUG_RE = re.compile(r"[a-z0-9_]+")


class GraphError(Exception):
    """Invalid input for the marker (a slug that is not a slug)."""


def graph_json(root: str | Path) -> Path:
    """Graph of a project: ``<root>/graphify-out/graph.json`` (the file Graphify writes)."""
    return Path(root) / "graphify-out" / "graph.json"


def marker_path(home: Path, slug: str) -> Path:
    """``cache/graphify/<slug>.json``; the slug is checked so it cannot leave that folder."""
    if not isinstance(slug, str) or SLUG_RE.fullmatch(slug) is None:
        raise GraphError(f"slug non valido: {slug!r} (ammessi lettere minuscole, cifre e _)")
    return home_mod.paths(Path(home)).cache_graphify / f"{slug}.json"


def read_marker(home: Path, slug: str) -> dict[str, Any] | None:
    """The marker, or ``None`` if it is missing, unreadable or incomplete (never an exception for a bad file)."""
    path = marker_path(home, slug)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) for k in ("graphify", "graph", "updated")):
        return None
    return data


def write_marker(home: Path, slug: str, graphify_version: str, graph_path: str | Path) -> Path:
    """Write the marker atomically and return its path."""
    path = marker_path(home, slug)
    data = {
        "graphify": graphify_version,
        "graph": str(graph_path),
        "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return path


def environment_version(home: Path) -> str | None:
    """Graphify version recorded by the setup in ``venv/.limet2-env.json``; ``None`` if not readable."""
    try:
        data = json.loads(home_mod.paths(Path(home)).venv_marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    version = data.get("graphify") if isinstance(data, dict) else None
    return version if isinstance(version, str) and version else None


def is_stale(home: Path, slug: str) -> bool:
    """True if the graph must be extracted again: no usable marker, or another Graphify version.

    When the environment version is unknown the answer is also True: the safe side is to extract again.
    """
    marker = read_marker(home, slug)
    if marker is None:
        return True
    return marker["graphify"] != environment_version(home)
