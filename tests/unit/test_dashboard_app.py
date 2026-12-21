"""Tests of the dashboard application and its security (0005 T64; DB-02, BUG-15)."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest
from fastapi import APIRouter
from starlette.testclient import TestClient

from limet2.dashboard import app as app_mod
from limet2.dashboard.errors import ApiError
from limet2.dashboard.security import confined

TOKEN = "tok-" + "x" * 40
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
AUTH = {"X-Limet-Token": TOKEN}


@pytest.fixture
def dist(tmp_path):
    folder = tmp_path / "dist"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<p>ciao</p>", encoding="utf-8")
    (folder / "assets" / "a.js").write_text("var a=1", encoding="utf-8")
    return folder


@pytest.fixture
def app(tmp_path, dist):
    router = APIRouter()

    @router.get("/api/_eco")
    async def eco():
        return {"ok": True}

    @router.get("/api/_boom")
    async def boom():
        raise RuntimeError("segreto-interno")

    @router.get("/api/_err")
    async def err():
        raise ApiError(409, "Occupato", "un altro job", "Riprova")

    @router.get("/api/_num")
    async def num(n: int):
        return {"n": n}

    return app_mod.create_app(tmp_path / "home", TOKEN, PORT, static_dir=dist, routers=[router])


@pytest.fixture
def client(app):
    return TestClient(app, base_url=BASE, raise_server_exceptions=False)


def test_u509_senza_token_o_con_token_sbagliato_401(client):
    for headers in ({}, {"X-Limet-Token": "sbagliato"}, {"X-Limet-Token": ""}, {"X-Limet-Token": TOKEN + "x"}, {"X-Limet-Token": TOKEN[:-1]}):
        r = client.get("/api/_eco", headers=headers)
        assert r.status_code == 401 and set(r.json()) == {"errore", "causa", "rimedio"}
    assert client.get("/api/_eco", headers=AUTH).status_code == 200


def test_u510_il_token_si_confronta_con_compare_digest(client, monkeypatch):
    seen = []
    import hmac

    real = hmac.compare_digest
    monkeypatch.setattr(hmac, "compare_digest", lambda a, b: seen.append((a, b)) or real(a, b))
    assert client.get("/api/_eco", headers=AUTH).status_code == 200
    assert seen == [(TOKEN.encode(), TOKEN.encode())]


def test_u511_host_estraneo_400_su_ogni_percorso(client):
    for host in ("evil.example", f"evil.example:{PORT}", "127.0.0.1", f"127.0.0.1:{PORT + 1}", f"127.0.0.1.evil.com:{PORT}"):
        for path in ("/api/health", "/", "/api/_eco"):
            r = client.get(path, headers={"Host": host, **AUTH})
            assert r.status_code == 400, (host, path)


def test_u512_localhost_con_la_porta_giusta_e_ammesso(client):
    assert client.get("/api/health", headers={"Host": f"localhost:{PORT}"}).status_code == 200
    assert client.get("/api/health", headers={"Host": f"LOCALHOST:{PORT}"}).status_code == 200


def test_u513_nessun_header_cors_e_preflight_senza_consenso(client):
    r = client.options("/api/_eco", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET", **AUTH})
    assert r.status_code == 405
    assert client.options("/api/_eco", headers={"Origin": "http://evil.example"}).status_code == 405
    for response in (r, client.get("/api/health", headers={"Origin": "http://evil.example"}), client.get("/", headers={"Origin": "http://evil.example"})):
        assert not [h for h in response.headers if h.lower().startswith("access-control-")]


def test_u514_health_senza_token_con_la_versione(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["versione"] == app_mod.__version__


def test_u515_gli_statici_non_chiedono_il_token(client):
    assert "ciao" in client.get("/").text
    assert client.get("/assets/a.js").text == "var a=1"


def test_u515b_le_pagine_html_hanno_csp_e_l_api_non(client):
    page = client.get("/")
    assert "content-security-policy" in page.headers
    assert "object-src 'none'" in page.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert "content-security-policy" not in client.get("/api/health").headers


def test_u516_errori_nella_forma_errore_causa_rimedio(client):
    r = client.get("/api/_err", headers=AUTH)
    assert r.status_code == 409 and r.json() == {"errore": "Occupato", "causa": "un altro job", "rimedio": "Riprova"}
    r = client.get("/api/_num?n=abc", headers=AUTH)
    assert r.status_code == 422 and set(r.json()) == {"errore", "causa", "rimedio"}
    r = client.get("/api/non-esiste", headers=AUTH)
    assert r.status_code == 404 and r.json()["causa"] == "Not Found"


def test_u517_errore_imprevisto_500_senza_dettagli_interni(client):
    r = client.get("/api/_boom", headers=AUTH)
    assert r.status_code == 500 and "segreto-interno" not in r.text and r.json()["causa"] == "RuntimeError"


def test_u518_il_token_non_finisce_nei_log(client, caplog):
    caplog.set_level(logging.DEBUG)
    client.get("/api/_eco", headers=AUTH)
    client.get("/api/_eco", headers={"X-Limet-Token": "sbagliato-segreto"})
    client.get("/api/_boom", headers=AUTH)
    assert TOKEN not in caplog.text and "sbagliato-segreto" not in caplog.text


def test_u519_confined_accetta_il_dentro_e_rifiuta_il_fuori(tmp_path):
    base = tmp_path / "limet"
    (base / "sub").mkdir(parents=True)
    assert confined(base, "sub/a.md") == (base / "sub" / "a.md").resolve()
    for bad in ("../x", "sub/../../x", str(tmp_path / "altro"), "..", "sub/../.."):
        with pytest.raises(ApiError) as e:
            confined(base, bad)
        assert e.value.status == 400, bad


def test_u520_confined_non_cade_su_un_prefisso_uguale(tmp_path):
    (tmp_path / "limet").mkdir()
    (tmp_path / "limet-altro").mkdir()
    with pytest.raises(ApiError):
        confined(tmp_path / "limet", "../limet-altro/x")


@pytest.mark.skipif(os.name == "nt", reason="i symlink su Windows richiedono privilegi")
def test_u521_confined_segue_i_symlink(tmp_path):
    base = tmp_path / "limet"
    base.mkdir()
    (tmp_path / "fuori").mkdir()
    (base / "link").symlink_to(tmp_path / "fuori")
    with pytest.raises(ApiError):
        confined(base, "link/x")


def test_u522_un_percorso_con_nul_e_un_400(tmp_path):
    with pytest.raises(ApiError) as e:
        confined(tmp_path, "a\0b")
    assert e.value.status == 400


def test_u523_senza_dist_la_radice_risponde_con_un_avviso(tmp_path):
    a = app_mod.create_app(tmp_path / "home", TOKEN, PORT, static_dir=tmp_path / "manca")
    r = TestClient(a, base_url=BASE).get("/")
    assert r.status_code == 200 and "dashboard/dist" in r.text


def test_u524_nessuna_scrittura_in_copilot_e_factory_consuma_il_token(tmp_path, monkeypatch, client):
    fake_home = tmp_path / "userhome"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    client.get("/api/health")
    client.get("/api/_eco", headers=AUTH)
    assert list(fake_home.iterdir()) == []
    monkeypatch.setenv(app_mod.ENV_TOKEN, "da-ambiente")
    monkeypatch.setenv(app_mod.ENV_PORT, "9001")
    monkeypatch.setenv("LIMET2_HOME", str(tmp_path / "h2"))
    built = app_mod.factory()
    assert built.state.token == "da-ambiente" and built.state.port == 9001
    assert app_mod.ENV_TOKEN not in os.environ


def test_u524b_la_factory_registra_tutte_le_rotte_api(tmp_path, monkeypatch):
    monkeypatch.setenv(app_mod.ENV_TOKEN, "t")
    monkeypatch.setenv(app_mod.ENV_PORT, "9001")
    monkeypatch.setenv("LIMET2_HOME", str(tmp_path / "h3"))
    web = TestClient(app_mod.factory(), base_url="http://127.0.0.1:9001")
    for percorso in [
        "/api/projects",
        "/api/jobs",
        "/api/settings/generale",
        "/api/doctor",
        "/api/qdrant",
        "/api/docs/manuale/index",
        "/api/docs/manuale/en/index",
        "/api/playground",
    ]:
        r = web.get(percorso, headers={"x-limet-token": "t"})
        assert r.status_code != 404, percorso
    r = web.get("/api/artifacts", headers={"x-limet-token": "t"})
    assert r.json()["errore"] == "Progetto sconosciuto"  # a content route, not the generic 404
