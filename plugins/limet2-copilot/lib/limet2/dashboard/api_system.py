"""System API: doctor, Copilot (read-only), Qdrant of the plugin, setup status, info (DB-07, API-02, 21, 22, 29, 30)."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from limet2 import __version__
from limet2 import config as config_mod
from limet2 import doctor, qdrant, qdrant_ctl, registry
from limet2 import home as home_mod
from limet2.dashboard.doctor_it import localize
from limet2.dashboard.errors import ApiError

router = APIRouter()

LICENSE = "MIT"
PLUGIN = "limet2-copilot"
COPILOT_COMMANDS = {
    "aggiorna": f"copilot plugin update {PLUGIN}",
    "verifica": "copilot plugin list",
    "disinstalla": f"copilot plugin uninstall {PLUGIN}",
}
_SETUP_LINE = re.compile(r"^\S+\s+\[([SR]\d)\]\s+(\S+)\s+(.*\S)\s*$")
_SETUP_LOG = re.compile(r"^setup-\d{8}-\d{6}\.log$")
QDRANT_ACTIONS = ("start", "stop", "restart")


def _home(request: Request) -> Path:
    return request.app.state.home


def _context(request: Request, project: str | None = None) -> doctor.Context:
    home = _home(request)
    overrides = getattr(request.app.state, "context_overrides", {})
    return doctor.Context(home, home_mod.PLUGIN_DIR, home, os.environ, project, **overrides)


@router.get("/api/doctor")
def run_doctor(request: Request, project: str | None = None, lang: str | None = None):
    if project is not None:
        try:
            known = project in registry.load(_home(request))
        except registry.RegistryError:
            known = False
        if not known:
            raise ApiError(404, "Progetto sconosciuto", project, "Scegli un progetto registrato")
    report = doctor.collect(_context(request, project))
    return localize(report) if lang == "it" else report


@router.get("/api/copilot")
def copilot(request: Request):
    ctx = _context(request)
    code, out = ctx.run(["copilot", "--version"], doctor.TIMEOUT_SLOW)
    if code != 0:
        return {"disponibile": False, "comandi": COPILOT_COMMANDS}
    first = out.strip().splitlines()[0] if out.strip() else ""
    result: dict[str, Any] = {"disponibile": True, "versione": first, "plugin": None, "comandi": COPILOT_COMMANDS}
    code, out = ctx.run(["copilot", "plugin", "list", "--json"], doctor.TIMEOUT_SLOW)
    if code != 0:
        return result
    try:
        data = json.loads(out)
    except ValueError:
        return result
    items = data.get("plugins") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return result
    names = [str(p.get("name", "")) if isinstance(p, dict) else str(p) for p in items]
    mine = next((p for p in items if isinstance(p, dict) and p.get("name") == PLUGIN), None)
    result["plugin"] = {
        "installato": mine is not None,
        "versione": mine.get("version") if mine else None,
        "abilitato": mine.get("enabled", True) is not False if mine else None,
    }
    result["plugin_installati"] = names
    return result


def _qdrant_state(request: Request) -> dict[str, Any]:
    home = _home(request)
    values = config_mod.load(home).values
    url = str(values.get("infra.qdrant.url", qdrant.DEFAULT_URL))
    managed = bool(values.get("infra.qdrant.managed", True))
    ctl = getattr(request.app.state, "qdrant_ctl", qdrant_ctl)
    state = ctl.status(home_mod.paths(home).qdrant, url, managed)
    return {
        "gestito": managed,
        "url": url,
        "stato": state.state,
        "raggiungibile": bool(state.ready),
        "pid": state.pid,
        "versione": state.version,
        "dettaglio": state.detail,
    }


@router.get("/api/qdrant")
def qdrant_status(request: Request):
    return _qdrant_state(request)


@router.post("/api/qdrant/{action}")
def qdrant_action(action: str, request: Request):
    if action not in QDRANT_ACTIONS:
        raise ApiError(404, "Azione sconosciuta", action, "Usa: " + ", ".join(QDRANT_ACTIONS))
    home = _home(request)
    ctl = getattr(request.app.state, "qdrant_ctl", qdrant_ctl)
    from limet2 import playground

    try:
        with playground.service_guard(home):
            before = _qdrant_state(request)
            if not before["gestito"]:
                raise ApiError(
                    409, "Qdrant esterno", f"{before['url']} è {'raggiungibile' if before['raggiungibile'] else 'non raggiungibile'}",
                    "La dashboard controlla solo il Qdrant del plugin (infra.qdrant.managed: sì)",
                )
            if before["stato"] == qdrant_ctl.ESTRANEO:
                raise ApiError(409, "Porta occupata da un altro programma", before["url"], "Libera la porta o cambia infra.qdrant.url: il programma estraneo non viene toccato")
            values = config_mod.load(home).values
            manifest = playground.validate_playground_config(home, values)
            if action in ("stop", "restart"):
                if manifest is None:
                    ctl.stop(home_mod.paths(home).qdrant)
                else:
                    playground.stop_playground_qdrant(home, manifest)
                qdrant.forget(before["url"])
            if action in ("start", "restart"):
                qdrant.ensure_running(home, values, force=True, ctl=ctl)
            return _qdrant_state(request)
    except playground.PlaygroundError as e:
        raise ApiError(
            409,
            "Operazione Qdrant bloccata",
            str(e),
            "Avvia la dashboard dalla sessione corrente del playground o attendi il job in corso",
        ) from None
    except (qdrant.QdrantError, qdrant_ctl.QdrantCtlError, config_mod.ConfigError) as e:
        raise ApiError(500, "Operazione su Qdrant non riuscita", str(e).splitlines()[0] if str(e) else type(e).__name__, "Controlla qdrant.log nella cartella dei log") from None


@router.get("/api/setup/status")
def setup_status(request: Request):
    logs = home_mod.paths(_home(request)).logs
    candidates = sorted((p for p in logs.glob("setup-*.log") if _SETUP_LOG.match(p.name)), key=lambda p: p.name) if logs.is_dir() else []
    if not candidates:
        return {"disponibile": False, "passi": []}
    latest = candidates[-1]
    steps: dict[str, dict[str, str]] = {}
    for line in latest.read_text(encoding="utf-8", errors="replace").splitlines():
        found = _SETUP_LINE.match(line)
        if found:
            steps[found.group(1)] = {"id": found.group(1), "stato": found.group(2), "titolo": found.group(3)}
    modified = datetime.fromtimestamp(latest.stat().st_mtime).astimezone().isoformat(timespec="seconds")
    return {"disponibile": True, "log": latest.name, "aggiornato_il": modified, "passi": list(steps.values())}


@router.post("/api/shutdown")
def shutdown(request: Request):
    """Stop the dashboard itself, after the answer has been sent."""
    import threading

    from limet2 import launch

    home = _home(request)

    def _stop() -> None:
        if launch.stop(home) != "fermata":
            os._exit(0)

    threading.Timer(0.5, _stop).start()
    return {"fermata": True}


@router.get("/api/info")
def info(request: Request):
    paths = home_mod.paths(_home(request))
    return {
        "versione": __version__,
        "licenza": LICENSE,
        "cartella_dati": str(paths.home),
        "plugin": str(home_mod.PLUGIN_DIR),
        "percorsi": {
            "configurazione": str(paths.config),
            "progetti": str(paths.projects),
            "log": str(paths.logs),
            "job": str(paths.jobs),
            "backup": str(paths.backups),
            "qdrant": str(paths.qdrant),
        },
    }
