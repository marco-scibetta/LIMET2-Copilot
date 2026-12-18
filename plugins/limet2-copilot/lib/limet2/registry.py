"""Project registry: ``projects.json`` (CD-06).

Standard library only. The registry is new for every installation: it starts
empty and never imports another registry (DEC-14). The file maps each slug to
the project entry; the Qdrant collection of a project is ``CRB_<slug>``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping

from limet2 import home as home_mod
from limet2.config_schema import PROJECT_SCHEMA, check_value, flatten, unflatten
from limet2.fsutil import atomic_write_text


class RegistryError(Exception):
    """The registry or a project entry is not valid."""


def slugify(name: str) -> str:
    """Lowercase; every run of non-alphanumeric characters becomes ``_`` (CEREBRO compatible)."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not slug:
        raise RegistryError(f"nome progetto non valido: {name!r}")
    return slug


def load(home: Path) -> dict[str, dict[str, Any]]:
    """Return the registry. A missing file is an empty registry."""
    path = home_mod.paths(home).projects
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        raise RegistryError(f"{path.name}: file non leggibile: {e}") from e
    except json.JSONDecodeError as e:
        raise RegistryError(f"{path.name}:{e.lineno}: JSON non valido: {e.msg}") from e
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise RegistryError(f"{path.name}: la radice deve essere una mappa slug → progetto")
    return data


def save(home: Path, registry: Mapping[str, Mapping[str, Any]]) -> None:
    """Write the registry atomically. A malformed file already on disk is never overwritten."""
    load(home)
    p = home_mod.paths(home)
    p.home.mkdir(parents=True, exist_ok=True)
    atomic_write_text(p.projects, json.dumps(registry, indent=2, ensure_ascii=False) + "\n")


def _check_project(project: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a project against PROJECT_SCHEMA and return its flat values."""
    flat = flatten(project)
    for key, value in flat.items():
        spec = PROJECT_SCHEMA.get(key)
        if spec is None:
            hint = " (lo slug si ricava dal nome)" if key == "slug" else ""
            raise RegistryError(f"{key}: chiave sconosciuta{hint}")
        if spec.secret:
            raise RegistryError(f"{key}: un segreto non va in projects.json, usa secrets.yaml (RF-20)")
        broken = check_value(spec, value)
        if broken:
            raise RegistryError(f"{key}: {broken}")
    for required in ("name", "root"):
        if required not in flat:
            raise RegistryError(f"{required}: campo obbligatorio")
    root = Path(flat["root"])
    if not root.is_absolute() or not root.is_dir():
        raise RegistryError(f"root: {flat['root']} non è una cartella assoluta esistente")
    for doc in flat.get("docs", []):
        if not (root / doc).exists():
            raise RegistryError(f"docs: {doc} non esiste")
    return flat


def add(home: Path, project: Mapping[str, Any]) -> str:
    """Register a project and return its slug. A duplicate slug is an error."""
    flat = _check_project(project)
    slug = slugify(flat["name"])
    registry = load(home)
    if slug in registry:
        raise RegistryError(f"slug duplicato: {slug}")
    for other in flat.get("linked", []):
        if other == slug or other not in registry:
            raise RegistryError(f"linked: progetto sconosciuto o uguale a sé stesso: {other}")
    registry[slug] = unflatten(flat)
    save(home, registry)
    return slug


def update(home: Path, slug: str, changes: Mapping[str, Any]) -> None:
    """Change flat keys of a registered project; the whole entry is validated again before it is written."""
    registry = load(home)
    if slug not in registry:
        raise RegistryError(f"progetto sconosciuto: {slug}")
    flat = flatten(registry[slug])
    flat.update(flatten(changes))
    checked = _check_project(flat)
    for other in checked.get("linked", []):
        if other == slug or other not in registry:
            raise RegistryError(f"linked: progetto sconosciuto o uguale a sé stesso: {other}")
    registry[slug] = unflatten(checked)
    save(home, registry)


def remove(home: Path, slug: str) -> None:
    """Remove a project and the links that point to it. The Qdrant collection is never touched."""
    registry = load(home)
    if slug not in registry:
        raise RegistryError(f"progetto sconosciuto: {slug}")
    del registry[slug]
    for entry in registry.values():
        if slug in entry.get("linked", []):
            entry["linked"] = [s for s in entry["linked"] if s != slug]
    save(home, registry)
