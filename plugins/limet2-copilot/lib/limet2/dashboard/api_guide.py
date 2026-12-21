"""Serves the built HTML guides (API-31): a closed list of languages, pages and assets, nothing else."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

from fastapi import FastAPI
from starlette.responses import FileResponse

from limet2 import home as home_mod
from limet2.dashboard.errors import ApiError
from limet2.dashboard.security import confined

GUIDE_DIR = home_mod.PLUGIN_DIR / "docs" / "html"
LANGS = ("it", "en")
PAGES = (
    "panoramica", "installazione", "primo-avvio", "dashboard", "impostazioni", "project-init", "workflow",
    "riferimento-comandi", "repository-remoti", "vscode", "risoluzione-problemi", "faq", "note-di-rilascio",
)
_ASSETS = {"docs.css": "text/css", "docs.js": "text/javascript"}
_INDEX = {"search-index.json": "application/json", "search-index.js": "text/javascript"}
_IMAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(png|jpg|jpeg|gif|svg|webp)$")


def _missing() -> ApiError:
    return ApiError(404, "Guida non trovata", "La pagina richiesta non esiste", "Apri la guida dall'indice")


def _send(base: Path, relative: str, media: str) -> FileResponse:
    target = confined(base, relative)
    if not target.is_file():
        raise _missing()
    return FileResponse(target, media_type=media, headers={"Cache-Control": "no-cache"})


def register(app: FastAPI, folder: Path) -> None:
    @app.get("/guide/assets/{name}")
    async def guide_asset(name: str):
        if name not in _ASSETS:
            raise _missing()
        return _send(folder, f"assets/{name}", _ASSETS[name])

    @app.get("/guide/assets/img/{name}")
    async def guide_image(name: str):
        if not _IMAGE.match(name):
            raise _missing()
        media = "image/svg+xml" if name.endswith(".svg") else None
        return _send(folder, f"assets/img/{name}", media or "application/octet-stream")

    @app.get("/guide/assets/manuale/img/{path:path}")
    async def manual_image(path: str):
        name = PurePosixPath(path)
        if (
            not name.parts
            or ".." in name.parts
            or any(part.startswith(".") for part in name.parts)
            or not _IMAGE.match(name.name)
        ):
            raise _missing()
        media = "image/svg+xml" if name.name.endswith(".svg") else None
        return _send(
            folder,
            f"assets/manuale/img/{name.as_posix()}",
            media or "application/octet-stream",
        )

    @app.get("/guide/{lang}/{name}")
    async def guide_file(lang: str, name: str):
        if lang not in LANGS:
            raise _missing()
        if name in _INDEX:
            return _send(folder, f"{lang}/{name}", _INDEX[name])
        slug, dot, ext = name.rpartition(".")
        if ext != "html" or not dot or slug not in PAGES:
            raise _missing()
        return _send(folder, f"{lang}/{name}", "text/html; charset=utf-8")
