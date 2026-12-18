"""Content API: search, artifacts, cycle status, Copilot sessions (DB-08, API-16…20)."""

from __future__ import annotations

import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from fastapi import APIRouter, Request

from limet2 import cycle, doctor, registry, status
from limet2.dashboard.api_system import _context
from limet2.dashboard.errors import ApiError
from limet2.mcp import cerebro, rpc

router = APIRouter()

MIN_LIMIT, MAX_LIMIT, DEFAULT_LIMIT = cerebro.MIN_LIMIT, cerebro.MAX_LIMIT, cerebro.DEFAULT_LIMIT
SCOPES = ("knowledge", "artefatti")
EXPECTED_ACTIVE = ("CHANGE_PROPOSAL.md", "SPEC", "DESIGN.md", "TEST_PLAN.md", "TASK_LIST.md")
EXPECTED_ARCHIVED = ("ARCHIVE_ENTRY.md", "TASK_LIST.md")
MAX_SESSIONS = 10
SNIPPET = 160


def _home(request: Request) -> Path:
    return request.app.state.home


def _entry(request: Request, slug: Any) -> dict[str, Any]:
    try:
        projects = registry.load(_home(request))
    except registry.RegistryError as e:
        raise ApiError(500, "projects.json non leggibile", str(e), "Correggi projects.json") from None
    if not isinstance(slug, str) or slug not in projects:
        raise ApiError(404, "Progetto sconosciuto", str(slug), "Scegli un progetto registrato")
    return projects[slug]


def _root(request: Request, slug: Any) -> Path:
    return Path(_entry(request, slug)["root"])


async def _body(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise ApiError(422, "Dati non validi", "Il corpo deve essere un oggetto JSON", "Invia JSON")
    return payload


def _limit(value: Any) -> int:
    if value is None:
        return DEFAULT_LIMIT
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_LIMIT <= value <= MAX_LIMIT:
        raise ApiError(422, "Limite non valido", f"limite deve essere un intero tra {MIN_LIMIT} e {MAX_LIMIT}", "Scegli un valore da 1 a 20")
    return value


def _documents(folder: Path) -> list[Path]:
    try:
        return sorted(p for p in folder.rglob("*.md") if p.is_file())
    except OSError:
        return []


def _search_artifacts(root: Path, query: str, limit: int) -> list[dict[str, Any]]:
    needle = query.casefold()
    found: list[dict[str, Any]] = []
    for area in ("changes", "archive"):
        base = root / "limet" / area
        for path in _documents(base):
            relative = path.relative_to(root).as_posix()
            text = cycle.read_text(path) or ""
            line_no, line = next(((n, t) for n, t in enumerate(text.splitlines(), 1) if needle in t.casefold()), (None, ""))
            by_name = needle in path.name.casefold()
            if not by_name and line_no is None:
                continue
            found.append({"file": relative, "riga": line_no, "estratto": line.strip()[:SNIPPET], "nel_nome": by_name})
    found.sort(key=lambda item: (not item["nel_nome"], item["file"]))
    return found[:limit]


@router.post("/api/search")
async def search(request: Request):
    body = await _body(request)
    query = body.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ApiError(422, "Testo mancante", "query deve essere un testo non vuoto", "Scrivi cosa cercare")
    limit = _limit(body.get("limite"))
    scope = body.get("ambito", "knowledge")
    if scope not in SCOPES:
        raise ApiError(422, "Ambito non valido", str(scope), "Usa: " + ", ".join(SCOPES))
    linked = body.get("collegati", True)
    if not isinstance(linked, bool):
        raise ApiError(422, "Dati non validi", "collegati deve essere true o false", "Invia un booleano")
    slug = body.get("project")
    root = _root(request, slug)
    if scope == "artefatti":
        return {"progetto": slug, "ambito": scope, "risultati": _search_artifacts(root, query, limit)}
    service = cerebro.Service(
        _home(request),
        environ=os.environ,
        cwd=root,
        ensure_running=getattr(request.app.state, "ensure_running", None),
    )
    try:
        answer = service.search({"query": query, "project": slug, "limit": limit, "include_linked": linked})
    except rpc.ToolError as e:
        raise ApiError(503, "Ricerca non disponibile", str(e), "Controlla Qdrant e Ollama in Diagnostica") from None
    return {
        "progetto": answer["project"],
        "ambito": scope,
        "risultati": [
            {
                "punteggio": r["score"],
                "testo": r["text"],
                "fonte": r["source"],
                "titolo": r["title"],
                "chunk": r["chunk_index"],
                "totale": r["total_chunks"],
                "progetto": r["project"],
            }
            for r in answer["results"]
        ],
        "errori": [{"progetto": e["project"], "errore": e["error"]} for e in answer["errors"]],
    }


def _expected(folder: Path, names: tuple[str, ...]) -> tuple[list[dict[str, Any]], list[str]]:
    present = cycle.cycle_documents(folder)
    rows: list[dict[str, Any]] = []
    missing: list[str] = []
    covered: set[str] = set()
    for name in names:
        matches = [p for p in present if p == name or (not name.endswith(".md") and p.startswith(name))]
        covered.update(matches)
        if matches:
            rows.extend({"nome": p, "presente": True, "atteso": True} for p in matches)
        else:
            rows.append({"nome": name if name.endswith(".md") else f"{name}*.md", "presente": False, "atteso": True})
            missing.append(rows[-1]["nome"])
    rows.extend({"nome": p, "presente": True, "atteso": False} for p in present if p not in covered)
    return rows, missing


def _cycle_row(folder: Path, state: str) -> dict[str, Any]:
    rows, missing = _expected(folder, EXPECTED_ACTIVE if state == "attivo" else EXPECTED_ARCHIVED)
    text = cycle.read_text(folder / "TASK_LIST.md")
    tasks = cycle.parse_tasks(text) if text else []
    return {
        "id": folder.name,
        "stato": state,
        "documenti": rows,
        "mancanti": missing,
        "avanzamento": {"fatti": sum(1 for t in tasks if t.status == "done"), "totale": len(tasks)} if tasks else None,
    }


def _tree(root: Path) -> list[dict[str, Any]]:
    cycles: list[dict[str, Any]] = []
    for area, state in (("changes", "attivo"), ("archive", "archiviato")):
        base = root / "limet" / area
        try:
            folders = sorted(p for p in base.iterdir() if p.is_dir())
        except OSError:
            folders = []
        cycles.extend(_cycle_row(f, state) for f in folders)
    return cycles


def _document_path(root: Path, name: str) -> Path:
    bad = ApiError(400, "Percorso non valido", name, "Indica un file .md sotto limet/changes o limet/archive, in relativo")
    if not name or "\x00" in name:
        raise bad
    windows, posix = PureWindowsPath(name), PurePosixPath(name)
    if windows.is_absolute() or posix.is_absolute() or windows.drive or name.startswith(("/", "\\")):
        raise bad
    if ".." in windows.parts or ".." in posix.parts:
        raise bad
    candidate = (root / PurePosixPath(name.replace("\\", "/"))).resolve()
    allowed = [(root / "limet" / area).resolve() for area in ("changes", "archive")]
    if candidate.suffix.lower() != ".md" or not any(candidate.is_relative_to(a) for a in allowed):
        raise bad
    return candidate


@router.get("/api/artifacts")
def artifacts(request: Request, project: str | None = None, file: str | None = None):
    root = _root(request, project)
    if file is None:
        return {"progetto": project, "cicli": _tree(root)}
    path = _document_path(root, file)
    if not path.is_file():
        raise ApiError(404, "Documento non trovato", file, "Aggiorna l'elenco degli artefatti")
    text = cycle.read_text(path)
    if text is None:
        raise ApiError(422, "Documento non leggibile", file, "Il file non è UTF-8 o supera 5 MB")
    return {"file": path.relative_to(root.resolve()).as_posix(), "contenuto": text}


@router.get("/api/cycle")
def cycle_status(request: Request, project: str | None = None):
    return status.collect(_root(request, project), _home(request))


def _inside(root: Path, cwd: Any) -> bool:
    if not isinstance(cwd, str) or not cwd:
        return False
    base, other = os.path.normcase(os.path.abspath(root)), os.path.normcase(os.path.abspath(cwd))
    return other == base or other.startswith(base.rstrip("\\/") + os.sep)


@router.get("/api/sessions")
def sessions(request: Request, project: str | None = None):
    root = _root(request, project)
    off = {"disponibile": False, "sessioni": []}
    code, out = _context(request).run(["copilot", "sessions", "list", "--json"], doctor.TIMEOUT_SLOW)
    if code != 0:
        return off
    try:
        items = json.loads(out).get("sessions")
    except (ValueError, AttributeError):
        return off
    if not isinstance(items, list) or not all(isinstance(i, dict) and isinstance(i.get("resumeId"), str) for i in items):
        return off
    mine = [i for i in items if _inside(root, i.get("cwd"))]
    mine.sort(key=lambda i: str(i.get("modifiedAt") or ""), reverse=True)
    keep = ("resumeId", "name", "modifiedAt", "cwd", "branch")
    return {"disponibile": True, "sessioni": [{k: i.get(k) for k in keep} for i in mine[:MAX_SESSIONS]]}
