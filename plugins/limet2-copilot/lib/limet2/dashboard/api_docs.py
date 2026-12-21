"""Serve generated Guide/Manual fragments inside the dashboard SPA (SP-09)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

from limet2 import home as home_mod
from limet2.dashboard import api_guide
from limet2.dashboard.errors import ApiError
from limet2.dashboard.security import confined

DOCS_DIR = home_mod.PLUGIN_DIR / "docs" / "html"
MANUAL_PAGES = (
    "index",
    "01-concetti",
    "02-installazione",
    "03-dashboard",
    "04-ciclo-limet",
    "05-cerebro-graphify",
    "06-db-mcp",
    "07-hook-guardrail",
    "08-repository-remoti",
    "09-vscode",
    "10-risoluzione-problemi",
    "11-comandi",
    "scenari",
    "playground",
)
router = APIRouter()


def _missing() -> ApiError:
    return ApiError(
        404,
        "Documento non trovato",
        "Il libro, la lingua o la pagina non appartengono al catalogo",
        "Apri il documento dall'indice della dashboard",
    )


def _read_json(relative: str) -> Any:
    target = confined(DOCS_DIR, relative)
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise _missing() from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ApiError(
            500,
            "Documento generato non valido",
            str(e),
            "Esegui il build della documentazione",
        ) from None


def _fragment(book: str, lang: str, page: str) -> dict[str, Any]:
    pages = api_guide.PAGES if book == "guide" else MANUAL_PAGES
    langs = api_guide.LANGS
    if lang not in langs or page not in pages:
        raise _missing()
    body = _read_json(f"fragments/{book}/{lang}/{page}.json")
    if (
        not isinstance(body, dict)
        or set(body) != {"title", "toc", "html", "anchors"}
        or not isinstance(body["title"], str)
        or not isinstance(body["toc"], list)
        or not isinstance(body["html"], str)
        or not isinstance(body["anchors"], list)
    ):
        raise ApiError(
            500,
            "Fragment documentazione non valido",
            "La forma generata non è quella attesa",
            "Esegui il build della documentazione",
        )
    return body


@router.get("/api/docs/{book}/{lang}/search")
def search_index(book: str, lang: str):
    if book == "guide":
        if lang not in api_guide.LANGS:
            raise _missing()
        relative = f"{lang}/search-index.json"
    elif book == "manuale":
        if lang not in api_guide.LANGS:
            raise _missing()
        relative = f"{lang}/manuale/search-index.json"
    else:
        raise _missing()
    data = _read_json(relative)
    if not isinstance(data, list):
        raise ApiError(
            500,
            "Indice documentazione non valido",
            "Serve un elenco di sezioni",
            "Esegui il build della documentazione",
        )
    return data


@router.get("/api/docs/guide/{lang}/{page}")
def guide_page(lang: str, page: str):
    return _fragment("guide", lang, page)


@router.get("/api/docs/manuale/{page}")
def manual_page(page: str):
    return _fragment("manuale", "it", page)


@router.get("/api/docs/manuale/{lang}/{page}")
def localized_manual_page(lang: str, page: str):
    return _fragment("manuale", lang, page)
