"""Projects API: list, register, change, remove, browse folders, open a folder (DB-05, API-07, 08, 27, 28)."""

from __future__ import annotations

import os
import string
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

from fastapi import APIRouter, Request

from limet2 import config as config_mod
from limet2 import graph, qdrant, registry
from limet2.config_schema import PROJECT_SCHEMA, check_value, flatten
from limet2.dashboard.errors import ApiError

router = APIRouter()

EDITABLE = {k: s for k, s in PROJECT_SCHEMA.items() if not s.secret and k != "name" and s.cfg_id in ("CFG-03",)}


def _home(request: Request) -> Path:
    return request.app.state.home


def _load(request: Request) -> dict[str, dict[str, Any]]:
    try:
        return registry.load(_home(request))
    except registry.RegistryError as e:
        raise ApiError(500, "projects.json non leggibile", str(e), "Correggi projects.json") from None


def effective_infra(home: Path, entry: Mapping[str, Any]) -> dict[str, Any]:
    """Global infrastructure values overlaid by the project's own ``infra.*`` overrides (BUG-24)."""
    values = dict(config_mod.load(home).values)
    own = flatten(entry)
    values.update({k: v for k, v in own.items() if k.startswith("infra.")})
    from limet2 import playground

    playground.validate_playground_config(home, values)
    return values


def _chunks(home: Path, slug: str, entry: Mapping[str, Any], state: dict[str, bool]) -> int | None:
    """Points of the project's collection; ``None`` when unknown. After one unreachable answer it stops asking."""
    if state.get("down"):
        return None
    values = effective_infra(home, entry)
    url = str(values.get("infra.qdrant.url", qdrant.DEFAULT_URL))
    try:
        with qdrant.contact_guard(home, values):
            return qdrant.Client(url).count(qdrant.collection_name(slug))
    except qdrant.QdrantError as e:
        if e.status is None:
            state["down"] = True
        return None


def _row(home: Path, slug: str, entry: Mapping[str, Any], state: dict[str, bool]) -> dict[str, Any]:
    marker = graph.read_marker(home, slug)
    root = str(entry.get("root", ""))
    return {
        "slug": slug,
        "nome": entry.get("name", slug),
        "root": root,
        "root_esiste": Path(root).is_dir(),
        "docs": list(entry.get("docs") or []),
        "collegati": list(entry.get("linked") or []),
        "analyze": entry.get("analyze") is True,
        "collection": qdrant.collection_name(slug),
        "chunk": _chunks(home, slug, entry, state),
        "grafo": {"presente": marker is not None, "aggiornato_il": marker["updated"] if marker else None},
    }


@router.get("/api/projects")
def list_projects(request: Request):
    home, state = _home(request), {}
    return {"progetti": [_row(home, slug, entry, state) for slug, entry in sorted(_load(request).items())]}


@router.get("/api/projects/{slug}/effective")
def project_effective(slug: str, request: Request):
    entry = _load(request).get(slug)
    if entry is None:
        raise ApiError(404, "Progetto sconosciuto", slug, "Scegli un progetto registrato")
    own = {k for k in flatten(entry) if k.startswith("infra.")}
    values = effective_infra(_home(request), entry)
    return {"slug": slug, "infrastruttura": {k: {"valore": v, "origine": "progetto" if k in own else "globale"} for k, v in sorted(values.items()) if k.startswith("infra.")}}


async def _json(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise ApiError(422, "Dati non validi", "Il corpo deve essere un oggetto JSON", "Invia JSON")
    return payload


@router.post("/api/projects", status_code=201)
async def add_project(request: Request):
    payload = await _json(request)
    unknown = [k for k in payload if k not in {"name", "root", "docs", "linked", "analyze", "include_changes", "include_archive", "modules", "graphify"}]
    if unknown:
        raise ApiError(422, "Campi non validi", ", ".join(sorted(unknown)), "Usa name, root, docs, linked e le opzioni del progetto")
    root = payload.get("root")
    if not isinstance(root, str) or not root.strip():
        raise ApiError(422, "Radice non valida", "root è obbligatoria", "Indica la cartella del progetto")
    root_path = Path(root).expanduser()
    if not root_path.is_absolute():
        raise ApiError(422, "Radice non valida", root, "Indica un percorso assoluto")
    entry = dict(payload)
    entry["root"] = str(root_path)
    if "docs" not in entry:
        entry["docs"] = ["docs"] if (root_path / "docs").is_dir() else []
    try:
        slug = registry.add(_home(request), entry)
    except registry.RegistryError as e:
        status = 409 if "duplicato" in str(e) else 422
        raise ApiError(status, "Progetto non registrato", str(e), "Cambia nome" if status == 409 else "Correggi i campi indicati") from None
    return {"slug": slug, "collection": qdrant.collection_name(slug), "docs": entry["docs"]}


@router.put("/api/projects/{slug}")
async def change_project(slug: str, request: Request):
    payload = await _json(request)
    values = payload.get("valori")
    if not isinstance(values, dict) or not values:
        raise ApiError(422, "Dati non validi", "Serve un oggetto «valori» con almeno una chiave", 'Invia {"valori": {"linked": ["altro"]}}')
    flat = flatten(values)
    problems = []
    for key, value in flat.items():
        spec = EDITABLE.get(key)
        if spec is None:
            problems.append(f"{key}: non modificabile da qui")
        else:
            broken = check_value(spec, value)
            if broken:
                problems.append(f"{key}: {broken}")
    if problems:
        raise ApiError(422, "Valori non validi", "; ".join(problems), "Correggi i campi indicati: non è stato scritto nulla")
    try:
        registry.update(_home(request), slug, flat)
    except registry.RegistryError as e:
        status = 404 if "sconosciuto:" in str(e) and not str(e).startswith("linked") else 422
        raise ApiError(status, "Progetto non modificato", str(e), "Controlla i valori") from None
    return {"slug": slug, "modificati": sorted(flat)}


@router.delete("/api/projects/{slug}")
def delete_project(slug: str, request: Request):
    try:
        registry.remove(_home(request), slug)
    except registry.RegistryError as e:
        raise ApiError(404, "Progetto sconosciuto", str(e), "Scegli un progetto registrato") from None
    return {"rimosso": slug, "collection_conservata": qdrant.collection_name(slug)}


def _drives() -> list[Path]:
    return [Path(f"{d}:\\") for d in string.ascii_uppercase if Path(f"{d}:\\").exists()]


@router.get("/api/fs/browse")
def browse(request: Request, path: str | None = None):
    if not path:
        start = _drives() if os.name == "nt" else [Path("/")]
        return {"percorso": "", "superiore": None, "cartelle": [{"nome": str(p), "percorso": str(p)} for p in start]}
    folder = Path(path)
    if not folder.is_absolute() or not folder.is_dir():
        raise ApiError(400, "Cartella inesistente", path, "Scegli una cartella esistente")
    try:
        children = sorted((c for c in folder.iterdir() if c.is_dir()), key=lambda c: c.name.lower())
    except OSError:
        raise ApiError(400, "Cartella non leggibile", path, "Scegli un'altra cartella") from None
    parent = folder.parent if folder.parent != folder else None
    return {
        "percorso": str(folder),
        "superiore": str(parent) if parent else "",
        "cartelle": [{"nome": c.name, "percorso": str(c)} for c in children],
    }


def open_in_file_manager(path: str) -> None:
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606 - the path is a registered root
    elif sys.platform == "darwin":
        subprocess.run(["open", path], check=True, timeout=10)
    else:
        subprocess.run(["xdg-open", path], check=True, timeout=10)


@router.post("/api/open-folder")
async def open_folder(request: Request):
    payload = await _json(request)
    asked = payload.get("percorso")
    if not isinstance(asked, str) or not asked:
        raise ApiError(422, "Dati non validi", "Serve «percorso»", "Indica la radice di un progetto registrato")
    roots = {os.path.normcase(os.path.abspath(str(e.get("root", "")))) for e in _load(request).values()}
    if os.path.normcase(os.path.abspath(asked)) not in roots:
        raise ApiError(400, "Cartella non registrata", asked, "Si aprono solo le radici dei progetti registrati")
    opener = getattr(request.app.state, "folder_opener", open_in_file_manager)
    try:
        opener(asked)
    except Exception:  # the file manager is outside our control: the path is the useful answer
        return {"aperta": False, "percorso": asked}
    return {"aperta": True, "percorso": asked}
