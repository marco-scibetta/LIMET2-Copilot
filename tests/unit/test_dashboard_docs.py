"""Documentation fragments served inside the dashboard SPA (T136, U971)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from limet2.dashboard import api_docs
from limet2.dashboard import app as app_mod

TOKEN = "tok-" + "x" * 40
PORT = 8767
AUTH = {"X-Limet-Token": TOKEN}


@pytest.fixture
def docs(tmp_path, monkeypatch):
    root = tmp_path / "html"
    fragment = {
        "title": "Pagina",
        "toc": [{"level": 2, "anchor": "parte", "title": "Parte"}],
        "html": '<h1 id="top">Pagina</h1><h2 id="parte">Parte</h2>',
        "anchors": ["top", "parte"],
    }
    search = [{"p": "index", "t": "Pagina", "a": "parte", "s": "Parte", "x": "testo"}]
    for lang in ("it", "en"):
        target = root / "fragments" / "guide" / lang
        target.mkdir(parents=True)
        (target / "panoramica.json").write_text(json.dumps(fragment), encoding="utf-8")
        guide = root / lang
        guide.mkdir(parents=True)
        (guide / "search-index.json").write_text(json.dumps(search), encoding="utf-8")
    for lang in ("it", "en"):
        manual = root / "fragments" / "manuale" / lang
        manual.mkdir(parents=True)
        (manual / "index.json").write_text(json.dumps(fragment), encoding="utf-8")
        static = root / lang / "manuale"
        static.mkdir(parents=True)
        (static / "search-index.json").write_text(json.dumps(search), encoding="utf-8")
    monkeypatch.setattr(api_docs, "DOCS_DIR", root)
    return root, fragment, search


@pytest.fixture
def client(tmp_path, docs):
    app = app_mod.create_app(
        tmp_path / "home",
        TOKEN,
        PORT,
        routers=[api_docs.router],
        static_dir=tmp_path / "nodist",
    )
    return TestClient(app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False)


def test_u971_fragments_are_allow_listed_and_json(client, docs):
    _, expected, _ = docs
    for path in (
        "/api/docs/guide/it/panoramica",
        "/api/docs/guide/en/panoramica",
        "/api/docs/manuale/index",
        "/api/docs/manuale/it/index",
        "/api/docs/manuale/en/index",
    ):
        response = client.get(path, headers=AUTH)
        assert response.status_code == 200 and response.json() == expected
        assert response.headers["content-type"].startswith("application/json")


@pytest.mark.parametrize(
    "path",
    [
        "/api/docs/guide/fr/panoramica",
        "/api/docs/guide/it/faq",
        "/api/docs/manuale/zz",
        "/api/docs/manuale/fr/index",
        "/api/docs/manuale/%2e%2e%2fsecret",
        "/api/docs/nope/it/search",
    ],
)
def test_u971_unknown_or_traversal_returns_404(client, path):
    response = client.get(path, headers=AUTH)
    assert response.status_code == 404


def test_u971_search_route_wins_over_guide_page_and_preserves_catalog(client, docs):
    _, _, search = docs
    response = client.get("/api/docs/guide/it/search", headers=AUTH)
    assert response.status_code == 200 and response.json() == search
    assert client.get("/api/docs/manuale/it/search", headers=AUTH).json() == search
    assert client.get("/api/docs/manuale/en/search", headers=AUTH).json() == search
    assert client.get("/api/docs/guide/it/search").status_code == 401


def test_u971_rejects_an_invalid_generated_fragment(client, docs):
    root, _, _ = docs
    (root / "fragments" / "manuale" / "it" / "index.json").write_text(
        '{"title": "solo titolo"}',
        encoding="utf-8",
    )
    response = client.get("/api/docs/manuale/index", headers=AUTH)
    assert response.status_code == 500 and "forma generata" in response.json()["causa"]
