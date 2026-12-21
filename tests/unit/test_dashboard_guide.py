"""T110: the /guide routes (API-31, U925…U932)."""

from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from limet2.dashboard import api_guide, app as app_mod

PORT = 8766
BASE = f"http://127.0.0.1:{PORT}"


@pytest.fixture
def guide(tmp_path):
    root = tmp_path / "html"
    for lang in ("it", "en"):
        (root / lang).mkdir(parents=True)
        (root / lang / "panoramica.html").write_text(f"<p>{lang} panoramica</p>", encoding="utf-8")
        (root / lang / "search-index.json").write_text("[]", encoding="utf-8")
        (root / lang / "search-index.js").write_text("window.LIMET_INDEX=[];", encoding="utf-8")
    (root / "assets" / "img").mkdir(parents=True)
    (root / "assets" / "docs.css").write_text("body{}", encoding="utf-8")
    (root / "assets" / "docs.js").write_text("1", encoding="utf-8")
    (root / "assets" / "img" / "shot.png").write_bytes(b"\x89PNG")
    (root / "assets" / "manuale" / "img" / "nested").mkdir(parents=True)
    (root / "assets" / "manuale" / "img" / "nested" / "manual.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "segreto.html").write_text("SEGRETO", encoding="utf-8")
    (root / "extra.html").write_text("non in elenco", encoding="utf-8")
    (root / "it" / "nascosta.html").write_text("non in elenco", encoding="utf-8")
    (root / "fr").mkdir()
    (root / "fr" / "panoramica.html").write_text("lingua non prevista", encoding="utf-8")
    (root / "it" / "panoramica.htm").write_text("estensione errata", encoding="utf-8")
    (root / "it" / "panoramica").write_text("senza estensione", encoding="utf-8")
    return root


@pytest.fixture
def client(tmp_path, guide):
    app = app_mod.create_app(tmp_path / "home", "tok-" + "x" * 40, PORT, static_dir=tmp_path / "nodist", guide_dir=guide)
    return TestClient(app, base_url=BASE)


def test_u925_pagina_valida_senza_token_con_tipo_html(client):
    r = client.get("/guide/it/panoramica.html")
    assert r.status_code == 200 and "it panoramica" in r.text
    assert r.headers["content-type"].startswith("text/html")
    assert "en panoramica" in client.get("/guide/en/panoramica.html").text


@pytest.mark.parametrize("path", [
    "/guide/fr/panoramica.html",
    "/guide/it/nascosta.html",
    "/guide/it/panoramica.htm",
    "/guide/it/panoramica",
    "/guide/it/faq.html",
    "/guide/it/.html",
])
def test_u926_lingua_pagina_o_estensione_fuori_elenco_danno_404(client, path):
    r = client.get(path)
    assert r.status_code == 404
    assert r.json()["errore"] == "Guida non trovata"


@pytest.mark.parametrize("path", [
    "/guide/it/..%2fsegreto.html",
    "/guide/it/..%2f..%2fsegreto.html",
    "/guide/%2e%2e/segreto.html",
    "/guide/assets/..%2f..%2fsegreto.html",
    "/guide/assets/img/..%2f..%2fsegreto.html",
    "/guide/it/%2e%2e%5csegreto.html",
])
def test_u927_nessun_percorso_fuori_cartella(client, path):
    r = client.get(path)
    assert r.status_code in (400, 404)
    assert "SEGRETO" not in r.text


def test_u928_indice_di_ricerca_e_asset_con_il_tipo_giusto(client):
    js = client.get("/guide/it/search-index.js")
    assert js.status_code == 200 and "LIMET_INDEX" in js.text and "javascript" in js.headers["content-type"]
    assert client.get("/guide/en/search-index.json").headers["content-type"].startswith("application/json")
    assert client.get("/guide/assets/docs.css").headers["content-type"].startswith("text/css")
    assert client.get("/guide/assets/docs.js").status_code == 200
    assert client.get("/guide/assets/img/shot.png").content == b"\x89PNG"
    manual = client.get("/guide/assets/manuale/img/nested/manual.svg")
    assert manual.status_code == 200 and "image/svg+xml" in manual.headers["content-type"]


def test_u929_asset_e_immagini_fuori_elenco_danno_404(client, guide):
    (guide / "assets" / "altro.txt").write_text("x", encoding="utf-8")
    (guide / "assets" / "img" / "nota.txt").write_text("x", encoding="utf-8")
    (guide / "assets" / "img" / ".nascosta.png").write_bytes(b"x")
    for path in ("/guide/assets/altro.txt", "/guide/assets/img/nota.txt", "/guide/assets/img/.nascosta.png", "/guide/assets/img/assente.png"):
        assert client.get(path).status_code == 404, path
    assert client.get("/guide/assets/manuale/img/../secret.svg").status_code in (400, 404)


def test_u930_guida_non_costruita_da_404_chiaro_e_non_500(tmp_path):
    app = app_mod.create_app(tmp_path / "home", "tok-" + "x" * 40, PORT, static_dir=tmp_path / "nodist", guide_dir=tmp_path / "manca")
    r = TestClient(app, base_url=BASE).get("/guide/it/panoramica.html")
    assert r.status_code == 404 and r.json()["errore"] == "Guida non trovata"


def test_u931_resta_il_controllo_dell_host(client):
    r = client.get("/guide/it/panoramica.html", headers={"Host": "evil.example:8766"})
    assert r.status_code == 400


def test_u932_l_elenco_delle_pagine_e_quello_del_generatore():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import build_docs

    assert api_guide.PAGES == build_docs.PAGES and api_guide.LANGS == build_docs.LANGS
