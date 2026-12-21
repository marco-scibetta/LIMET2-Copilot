"""Read and operate the isolated Playground from the dashboard (SP-10)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from limet2 import home as home_mod
from limet2 import jobs, launcher, playground
from limet2.dashboard.errors import ApiError

router = APIRouter()
KIND = "playground"


def _home(request: Request) -> Path:
    return Path(request.app.state.home)


def _exercise_catalog() -> dict[str, Any]:
    path = home_mod.PLUGIN_DIR / "playground" / "exercises.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ApiError(
            500,
            "Catalogo Playground non leggibile",
            str(e),
            "Reinstalla il plugin o ricostruisci il pacchetto",
        ) from None
    if not isinstance(data, dict) or not isinstance(data.get("exercises"), list):
        raise ApiError(
            500,
            "Catalogo Playground non valido",
            "Manca l'elenco exercises",
            "Reinstalla il plugin",
        )
    return data


def _manifest_view(manifest: playground.Manifest) -> dict[str, Any]:
    return {
        "id": manifest.id,
        "state": manifest.state,
        "phase": manifest.phase,
        "generation": manifest.generation,
        "plugin_version": manifest.plugin_version,
        "initialized_at": manifest.initialized_at,
        "last_reset_at": manifest.last_reset_at,
        "qdrant": {"url": manifest.qdrant_url, "port": manifest.qdrant_port},
        "dashboard": {"port": manifest.dashboard_port},
    }


def _project_rows(target: Path, state: str) -> list[dict[str, Any]]:
    if state != "ready":
        return []
    from limet2 import registry

    try:
        projects = registry.load(target)
    except registry.RegistryError as e:
        raise ApiError(
            500,
            "Registry Playground non valido",
            str(e),
            "Esegui playground reset",
        ) from None
    result = []
    for slug in ("pg_shop", "pg_lib"):
        entry = projects.get(slug)
        if entry is not None:
            result.append(
                {
                    "slug": slug,
                    "name": entry.get("name"),
                    "root": entry.get("root"),
                    "docs": list(entry.get("docs") or []),
                    "linked": list(entry.get("linked") or []),
                }
            )
    return result


def _store(request: Request) -> jobs.JobStore:
    state = request.app.state
    if getattr(state, "job_store", None) is None:
        state.job_store = jobs.JobStore(_home(request))
    return state.job_store


def _active_job(request: Request) -> dict[str, Any] | None:
    active = [
        job
        for job in _store(request).list()
        if job.get("tipo") == KIND and job.get("stato") in jobs.ACTIVE
    ]
    return active[0] if active else None


def status(request: Request) -> dict[str, Any]:
    target = playground.default_home()
    p = playground.paths(target)
    marker = None
    manifest = None
    error = None
    state = "not_initialized"
    phase = None
    try:
        if p.remove_marker.exists():
            marker = playground.load_remove_marker(target)
            if marker is not None:
                state, phase = "removing", marker.phase
        if marker is None and p.manifest.exists():
            raw = playground.read_manifest_candidate(target)
            main_raw = raw.get("main_home")
            if not isinstance(main_raw, str) or not Path(main_raw).is_absolute():
                raise playground.PlaygroundError(
                    "manifest playground: main_home mancante"
                )
            manifest = playground.load_manifest(target, Path(main_raw))
            state, phase = manifest.state, manifest.phase
        elif marker is None and target.exists() and any(target.iterdir()):
            raise playground.PlaygroundError(
                "cartella Playground esistente senza manifest valido"
            )
    except (OSError, playground.PlaygroundError) as e:
        state, phase, error = "error", None, str(e)
    catalog = _exercise_catalog()
    return {
        "state": state,
        "phase": phase,
        "error": error,
        "target": str(target),
        "ports": {
            "qdrant": playground.QDRANT_PORT,
            "dashboard": playground.DASHBOARD_PORT,
        },
        "manifest": _manifest_view(manifest) if manifest is not None else None,
        "projects": _project_rows(target, state),
        "exercises": catalog["exercises"],
        "catalog_version": catalog.get("catalog_version"),
        "job": _active_job(request),
        "actions_enabled": playground.same_path(_home(request), _home(request))
        and not playground.same_path(_home(request), target),
    }


@router.get("/api/playground")
def get_playground(request: Request):
    return status(request)


async def _body(request: Request) -> dict[str, Any]:
    try:
        data = await request.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ApiError(
            422,
            "Dati non validi",
            "Il corpo deve essere un oggetto JSON",
            "Invia la conferma richiesta",
        )
    return data


def _command(action: str, body: dict[str, Any]) -> list[str]:
    command = [sys.executable, "-m", "limet2.playground", "--internal", action]
    if action == "init" and body.get("confirm_model_download") is True:
        command.append("--confirm-model-download")
    if action == "remove":
        command.append("--yes")
    return command


@router.post("/api/playground/{action}", status_code=201)
async def action(action: str, request: Request):
    if action not in {"init", "reset", "remove"}:
        raise ApiError(
            404,
            "Azione Playground sconosciuta",
            action,
            "Usa init, reset o remove",
        )
    home = _home(request)
    target = playground.default_home()
    if playground.same_path(home, target):
        raise ApiError(
            409,
            "Operazione non consentita dalla dashboard del Playground",
            "Il job non può cancellare la home da cui sta leggendo il proprio stato",
            "Apri la dashboard dell'installazione principale",
        )
    body = await _body(request)
    if action == "init" and body.get("confirm_model_download") is not True:
        raise ApiError(
            409,
            "Conferma download richiesta",
            "Il download del modello è un consenso separato da init",
            "Conferma il download del modello prima di avviare",
        )
    if action in {"reset", "remove"} and body.get("confirmed") is not True:
        raise ApiError(
            409,
            "Conferma richiesta",
            f"{action} modifica lo stato o cancella il Playground",
            "Conferma l'operazione nella finestra di dialogo",
        )
    builder = getattr(request.app.state, "playground_command", _command)
    command = builder(action, body)
    env_builder = getattr(
        request.app.state,
        "playground_env",
        lambda: launcher.build_env(os.environ, home_mod.PLUGIN_DIR),
    )
    try:
        job = _store(request).start(
            KIND,
            "_playground",
            command,
            env=env_builder(),
        )
    except jobs.JobBusy as e:
        raise ApiError(
            409,
            "Operazione Playground già in corso",
            str(e),
            "Attendi il job attivo",
        ) from None
    except jobs.JobError as e:
        raise ApiError(
            500,
            "Job Playground non avviato",
            str(e),
            "Controlla l'ambiente del plugin",
        ) from None
    return {"job": job, "action": action}
