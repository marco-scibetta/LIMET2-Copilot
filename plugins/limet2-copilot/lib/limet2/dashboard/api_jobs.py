"""Jobs API: init, estimate, re-index, Graphify, model download, job list, log, cancel (DB-03, DB-06, API-09…15, 23)."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any, Sequence

from fastapi import APIRouter, Query, Request

from limet2 import config as config_mod
from limet2 import home as home_mod
from limet2 import ingest, jobs, launcher, qdrant, registry
from limet2.dashboard.api_projects import effective_infra
from limet2.dashboard.errors import ApiError

router = APIRouter()

MODES = ("incremental", "force", "clean")
UNKNOWN_RATE_CHUNKS = 1000  # same rule as the command line: an unknown time above this still needs a confirmation
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,100}$")


def _home(request: Request) -> Path:
    return request.app.state.home


def store(request: Request) -> jobs.JobStore:
    state = request.app.state
    if getattr(state, "job_store", None) is None:
        state.job_store = jobs.JobStore(state.home)
    return state.job_store


def default_command(args: Sequence[str]) -> tuple[list[str], dict[str, str]]:
    """The command of a job: the plugin environment's Python running ``limet2.cli`` (no shell string)."""
    return [sys.executable, "-m", "limet2.cli", *args], launcher.build_env(os.environ, home_mod.PLUGIN_DIR)


def _start(request: Request, kind: str, project: str | None, args: Sequence[str]) -> dict[str, Any]:
    build = getattr(request.app.state, "job_command", default_command)
    argv, env = build(args)
    try:
        return store(request).start(kind, project, argv, env=env)
    except jobs.JobBusy as e:
        raise ApiError(409, "C'è già un job in corso", f"{e} (job {e.active_id})", "Attendi la fine del job o annullalo") from None
    except jobs.JobError as e:
        raise ApiError(500, "Job non avviato", str(e), "Controlla l'ambiente del plugin") from None


async def _body(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise ApiError(422, "Dati non validi", "Il corpo deve essere un oggetto JSON", "Invia JSON")
    return payload


def _project(request: Request, slug: Any) -> dict[str, Any]:
    try:
        projects = registry.load(_home(request))
    except registry.RegistryError as e:
        raise ApiError(500, "projects.json non leggibile", str(e), "Correggi projects.json") from None
    if not isinstance(slug, str) or slug not in projects:
        raise ApiError(404, "Progetto sconosciuto", str(slug), "Scegli un progetto registrato")
    return projects[slug]


def _estimate(request: Request, slug: str) -> ingest.Estimate:
    entry = _project(request, slug)
    estimator = getattr(request.app.state, "estimator", ingest.estimate)
    try:
        home = _home(request)
        values = effective_infra(home, entry)
        with qdrant.contact_guard(home, values):
            return estimator(home, values, slug, True)
    except (ingest.IngestError, qdrant.QdrantError) as e:
        raise ApiError(503, "Stima non disponibile", str(e), "Controlla che Qdrant e Ollama siano raggiungibili") from None


def _needs_confirmation(request: Request, estimate: ingest.Estimate) -> bool:
    limit = int(config_mod.load(_home(request)).values.get("cerebro.reindex.confirm_minutes", 10))
    if estimate.minutes is None:
        return estimate.chunks > UNKNOWN_RATE_CHUNKS
    return estimate.minutes > limit


def _estimate_view(slug: str, estimate: ingest.Estimate, confirm: bool) -> dict[str, Any]:
    return {
        "progetto": slug,
        "chunk": estimate.chunks,
        "minuti": estimate.minutes,
        "chunk_al_secondo": estimate.chunk_per_s,
        "stimabile": estimate.minutes is not None,
        "fonte": estimate.fonte,
        "serve_conferma": confirm,
    }


@router.get("/api/estimate")
def estimate(request: Request, project: str | None = None):
    if not project:
        raise ApiError(400, "Serve il parametro project", "", "Aggiungi ?project=<slug>")
    result = _estimate(request, project)
    return _estimate_view(project, result, _needs_confirmation(request, result))


@router.post("/api/init", status_code=201)
async def init_project(request: Request):
    payload = await _body(request)
    name, root = payload.get("name"), payload.get("root")
    if not isinstance(name, str) or not name.strip():
        raise ApiError(422, "Nome non valido", "name è obbligatorio", "Indica il nome del progetto")
    if not isinstance(root, str) or not Path(root).is_absolute() or not Path(root).is_dir():
        raise ApiError(422, "Radice non valida", str(root), "Indica il percorso assoluto di una cartella esistente")
    docs = payload.get("docs")
    if docs is not None and (not isinstance(docs, list) or not all(isinstance(d, str) and d for d in docs)):
        raise ApiError(422, "Cartelle docs non valide", "docs deve essere un elenco di percorsi", "Correggi docs")
    for flag in ("graphify", "analyze"):
        if flag in payload and not isinstance(payload[flag], bool):
            raise ApiError(422, "Dati non validi", f"{flag} deve essere true o false", "Correggi il valore")
    slug = registry.slugify(name)
    if not slug:
        raise ApiError(422, "Nome non valido", name, "Usa lettere o cifre")
    try:
        if slug in registry.load(_home(request)):
            raise ApiError(409, "Progetto già registrato", slug, "Scegli un altro nome")
    except registry.RegistryError as e:
        raise ApiError(500, "projects.json non leggibile", str(e), "Correggi projects.json") from None
    args = ["init", name, "--root", root]
    if docs:
        args += ["--docs", *docs]
    if payload.get("graphify"):
        args.append("--graphify")
    if payload.get("analyze"):
        args.append("--analyze")
    return _start(request, "init", slug, args)


@router.post("/api/reindex")
async def reindex(request: Request):
    payload = await _body(request)
    mode = payload.get("mode", "incremental")
    if mode not in MODES:
        raise ApiError(422, "Modalità non valida", str(mode), "Usa: " + ", ".join(MODES))
    if "confirm" in payload and not isinstance(payload["confirm"], bool):
        raise ApiError(422, "Dati non validi", "confirm deve essere true o false", "Correggi il valore")
    asked = payload.get("project")
    if asked is not None:
        _project(request, asked)
        slugs = [asked]
    else:
        slugs = sorted(registry.load(_home(request)))
        if not slugs:
            raise ApiError(409, "Nessun progetto registrato", "", "Registra un progetto con Nuovo")
    refused: list[dict[str, Any]] = []
    estimates: list[dict[str, Any]] = []
    if mode != "incremental":
        for slug in slugs:
            try:
                found = _estimate(request, slug)
            except ApiError as e:
                refused.append({"progetto": slug, "errore": e.errore, "causa": e.causa})
                continue
            estimates.append(_estimate_view(slug, found, _needs_confirmation(request, found)))
        if asked is not None and refused:
            raise ApiError(503, refused[0]["errore"], refused[0]["causa"], "Controlla che Qdrant e Ollama siano raggiungibili")
        if any(e["serve_conferma"] for e in estimates) and payload.get("confirm") is not True:
            return {"conferma_richiesta": True, "stime": estimates, "avviati": [], "rifiutati": refused}
    skip = {r["progetto"] for r in refused}
    started: list[dict[str, Any]] = []
    for slug in slugs:
        if slug in skip:
            continue
        try:
            started.append(_start(request, "reindex", slug, ["reindex", "--project", slug, "--mode", mode]))
        except ApiError as e:
            if asked is not None:
                raise
            refused.append({"progetto": slug, "errore": e.errore, "causa": e.causa})
    return {"conferma_richiesta": False, "stime": estimates, "avviati": started, "rifiutati": refused}


@router.post("/api/graphify", status_code=201)
async def graphify(request: Request):
    slug = (await _body(request)).get("project")
    _project(request, slug)
    return _start(request, "graphify", slug, ["graphify", "--project", slug])


@router.post("/api/ollama/pull", status_code=201)
async def ollama_pull(request: Request):
    model = (await _body(request)).get("model")
    if model is None:
        model = config_mod.load(_home(request)).values.get("infra.ollama.model")
    if not isinstance(model, str) or not _MODEL.match(model):
        raise ApiError(422, "Modello non valido", str(model), "Indica un nome modello, per esempio embeddinggemma")
    return _start(request, "ollama-pull", None, ["ollama-pull", "--model", model])


@router.get("/api/jobs")
def list_jobs(request: Request):
    return {"job": store(request).list()}


def _job(request: Request, job_id: str) -> dict[str, Any]:
    try:
        return store(request).get(job_id)
    except jobs.JobNotFound as e:
        raise ApiError(404, "Job sconosciuto", str(e), "Scegli un job dell'elenco") from None


@router.get("/api/jobs/{job_id}")
def get_job(job_id: str, request: Request):
    return _job(request, job_id)


@router.get("/api/jobs/{job_id}/log")
def job_log(job_id: str, request: Request, offset: int = Query(0)):
    _job(request, job_id)
    try:
        text, next_offset = store(request).log(job_id, offset)
    except jobs.JobError as e:
        raise ApiError(422, "Offset non valido", str(e), "Usa l'offset restituito dalla chiamata precedente") from None
    return {"testo": text, "offset": next_offset}


@router.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request):
    _job(request, job_id)
    try:
        return store(request).cancel(job_id)
    except jobs.JobError as e:
        raise ApiError(409, "Job già concluso", str(e), "Non c'è nulla da annullare") from None
