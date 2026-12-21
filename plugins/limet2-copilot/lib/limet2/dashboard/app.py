"""The dashboard application: security, error shape, health and the built frontend (DB-01, DB-02)."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from typing import Sequence

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import HTMLResponse
from starlette.staticfiles import StaticFiles

from limet2 import __version__, home as home_mod
from limet2.dashboard import api_guide
from limet2.dashboard.errors import ApiError, error_response
from limet2.dashboard.security import SecurityMiddleware

DIST = home_mod.PLUGIN_DIR / "dashboard" / "dist"
ENV_TOKEN = "LIMET2_DASHBOARD_TOKEN"
ENV_PORT = "LIMET2_DASHBOARD_PORT"

_PLACEHOLDER = (
    "<!doctype html><meta charset=utf-8><title>LIMET2</title>"
    "<p>L'interfaccia non è stata costruita: manca <code>dashboard/dist</code>.</p>"
)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def create_app(home: Path, token: str, port: int, static_dir: Path | None = None, routers: Sequence[APIRouter] = (), guide_dir: Path | None = None) -> FastAPI:
    """Everything the app needs comes in as arguments, so tests need no process and no network."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.home, app.state.token, app.state.port = Path(home), token, port

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, e: ApiError):
        return error_response(e.status, e.errore, e.causa, e.rimedio)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, e: StarletteHTTPException):
        return error_response(e.status_code, "Richiesta non valida" if e.status_code < 500 else "Errore interno", str(e.detail))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, e: RequestValidationError):
        return error_response(422, "Dati non validi", "; ".join(str(x.get("msg")) for x in e.errors()))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, e: Exception):
        return error_response(500, "Errore interno", type(e).__name__, "Controlla il log della dashboard")

    @app.get("/api/health")
    async def health():
        return {"ok": True, "versione": __version__}

    for router in routers:
        app.include_router(router)

    api_guide.register(app, Path(guide_dir) if guide_dir is not None else api_guide.GUIDE_DIR)

    folder = Path(static_dir) if static_dir is not None else DIST
    if folder.is_dir():
        app.mount("/", StaticFiles(directory=folder, html=True), name="static")
    else:
        @app.get("/")
        async def placeholder():
            return HTMLResponse(_PLACEHOLDER)

    app.add_middleware(SecurityMiddleware, token=token, port=port)
    return app


def factory() -> FastAPI:
    """Entry point of ``uvicorn --factory``: the token comes from the environment and is not kept there."""
    token = os.environ.pop(ENV_TOKEN, "") or new_token()
    from limet2.dashboard import (
        api_content,
        api_docs,
        api_jobs,
        api_playground,
        api_projects,
        api_settings,
        api_system,
    )

    routers = [
        api_system.router,
        api_projects.router,
        api_jobs.router,
        api_settings.router,
        api_content.router,
        api_docs.router,
        api_playground.router,
    ]
    return create_app(home_mod.resolve(), token, int(os.environ[ENV_PORT]), routers=routers)
