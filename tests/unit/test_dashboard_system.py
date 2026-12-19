"""T68 - system API of the dashboard (U582…U593)."""

from __future__ import annotations

import json
import os
from datetime import datetime

import pytest
from starlette.testclient import TestClient

from limet2 import __version__, qdrant, qdrant_ctl
from limet2 import config as config_mod
from limet2 import home as home_mod
from limet2.dashboard import api_system
from limet2.dashboard import app as app_mod
from test_cerebro_cli import Ambiente, amb  # noqa: F401

TOKEN = "tok-" + "x" * 40
PORT = 8765
HEAD = {"X-Limet-Token": TOKEN}


class FakeCtl:
    ESTRANEO = qdrant_ctl.ESTRANEO
    QdrantCtlError = qdrant_ctl.QdrantCtlError

    def __init__(self, state=qdrant_ctl.FERMO, ready=False):
        self.state, self.ready, self.calls = state, ready, []

    def status(self, qdir, url, managed=True):
        return qdrant_ctl.QdrantStatus(self.state, url, 4242 if self.state == qdrant_ctl.ATTIVO else None, "1.0", self.ready, "")

    def start(self, qdir, binary, config, url, **kw):
        self.calls.append("start")
        self.state, self.ready = qdrant_ctl.ATTIVO, True

    def stop(self, qdir, timeout=10):
        self.calls.append("stop")
        self.state, self.ready = qdrant_ctl.FERMO, False
        return True


def copilot_run(version=(0, "GitHub Copilot CLI 1.0.128"), plugins=(0, "[]")):
    def run(argv, timeout):
        if argv[:2] == ["copilot", "--version"]:
            return version
        if argv[:3] == ["copilot", "plugin", "list"]:
            return plugins
        return 127, "command not found"

    return run


@pytest.fixture
def api(amb):  # noqa: F811
    amb.progetto("alfa")
    app = app_mod.create_app(amb.home, TOKEN, PORT, routers=[api_system.router])
    app.state.context_overrides = {"run": copilot_run()}
    client = TestClient(app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False, headers=HEAD)
    client.amb, client.app_ = amb, app
    return client


def manage(amb, managed):
    config_mod.save(amb.home, {**config_mod.file_values(amb.home), "infra.qdrant.managed": managed})


def checks(report):
    return {c["id"]: c for c in report["checks"]}


def test_u582_doctor_uses_effective_config(api):
    report = api.get("/api/doctor").json()
    found = checks(report)
    assert found["qdrant"]["status"] == "ok" and found["ollama"]["status"] == "ok"
    assert "summary" in report and report["home"] == str(api.amb.home)
    config_mod.save(api.amb.home, {**config_mod.file_values(api.amb.home), "infra.qdrant.url": "http://127.0.0.1:9"})
    broken = checks(api.get("/api/doctor").json())
    assert broken["qdrant"]["status"] != "ok"


def test_t87_doctor_language(api):
    english = checks(api.get("/api/doctor").json())
    assert english["data-dir"]["title"] == "Data folder"
    assert checks(api.get("/api/doctor", params={"lang": "en"}).json())["data-dir"]["title"] == "Data folder"
    italian = checks(api.get("/api/doctor", params={"lang": "it"}).json())
    assert italian["data-dir"]["title"] == "Cartella dati" and italian["qdrant"]["status"] == english["qdrant"]["status"]


def test_u583_doctor_project_param(api):
    assert api.get("/api/doctor", params={"project": "zzz"}).status_code == 404
    report = api.get("/api/doctor", params={"project": "alfa"}).json()
    assert report["project"] == "alfa"


def test_u584_copilot_missing_command(api):
    api.app_.state.context_overrides = {"run": copilot_run(version=(127, "command not found"))}
    r = api.get("/api/copilot").json()
    assert r["disponibile"] is False and "update" in r["comandi"]["aggiorna"]


def test_u585_copilot_version_and_plugin(api):
    plugins = json.dumps({"plugins": [{"name": "limet2-copilot", "version": "0.2.0", "enabled": True}, {"name": "altro"}]})
    api.app_.state.context_overrides = {"run": copilot_run(plugins=(0, plugins))}
    r = api.get("/api/copilot").json()
    assert r["disponibile"] is True and r["versione"] == "GitHub Copilot CLI 1.0.128"
    assert r["plugin"] == {"installato": True, "versione": "0.2.0", "abilitato": True}
    assert r["plugin_installati"] == ["limet2-copilot", "altro"]
    api.app_.state.context_overrides = {"run": copilot_run(plugins=(0, json.dumps([{"name": "altro"}])))}
    assert api.get("/api/copilot").json()["plugin"]["installato"] is False
    off = json.dumps([{"name": "limet2-copilot", "version": "0.2.0", "enabled": False}])
    api.app_.state.context_overrides = {"run": copilot_run(plugins=(0, off))}
    assert api.get("/api/copilot").json()["plugin"]["abilitato"] is False


def test_u586_copilot_plugin_list_failures(api):
    for bad in ((1, "boom"), (0, "non json"), (0, '"stringa"')):
        api.app_.state.context_overrides = {"run": copilot_run(plugins=bad)}
        r = api.get("/api/copilot").json()
        assert r["disponibile"] is True and r["plugin"] is None


def test_u587_qdrant_status_external(api):
    r = api.get("/api/qdrant").json()
    assert r["gestito"] is False and r["url"] == api.amb.qdrant.url


def test_u588_external_qdrant_refuses_actions(api):
    api.app_.state.qdrant_ctl = FakeCtl()
    for action in ("start", "stop", "restart"):
        r = api.post(f"/api/qdrant/{action}")
        assert r.status_code == 409 and api.amb.qdrant.url in r.json()["causa"]
    assert api.app_.state.qdrant_ctl.calls == []


def test_u589_managed_start_stop_restart(api, monkeypatch, tmp_path):
    manage(api.amb, True)
    binary = tmp_path / "qdrant.exe"
    binary.write_text("x", encoding="utf-8")
    monkeypatch.setattr(qdrant, "_binary", lambda paths, lock: binary)
    ctl = api.app_.state.qdrant_ctl = FakeCtl()
    r = api.post("/api/qdrant/start").json()
    assert ctl.calls == ["start"] and r["stato"] == "attivo" and r["raggiungibile"] is True
    assert api.post("/api/qdrant/stop").json()["stato"] == "fermo"
    assert ctl.calls == ["start", "stop"]
    api.post("/api/qdrant/restart")
    assert ctl.calls == ["start", "stop", "stop", "start"]


def test_u590_foreign_process_and_unknown_action(api):
    manage(api.amb, True)
    ctl = api.app_.state.qdrant_ctl = FakeCtl(state=qdrant_ctl.ESTRANEO)
    for action in ("start", "stop", "restart"):
        assert api.post(f"/api/qdrant/{action}").status_code == 409
    assert ctl.calls == []
    assert api.post("/api/qdrant/destroy").status_code == 404


def test_u591_start_failure_reports_error(api, monkeypatch, tmp_path):
    manage(api.amb, True)
    monkeypatch.setattr(qdrant, "_binary", lambda paths, lock: tmp_path / "manca.exe")
    api.app_.state.qdrant_ctl = FakeCtl()
    r = api.post("/api/qdrant/start")
    assert r.status_code == 500


def test_u592_setup_status_from_latest_log(api):
    logs = home_mod.paths(api.amb.home).logs
    assert api.get("/api/setup/status").json() == {"disponibile": False, "passi": []}
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "setup-20261201-100000.log").write_text("2026-12-01T10:00:00 [S1] ERRORE   Vecchio\n", encoding="utf-8")
    (logs / "setup-20261218-100000.log").write_text(
        "2026-12-18T10:00:00 [S1] OK       Prerequisiti\n"
        "2026-12-18T10:00:01         rimedio: ignora\n"
        "2026-12-18T10:00:02 [S2] ERRORE   Cartelle\n"
        "2026-12-18T10:00:03 [S2] OK       Cartelle\n"
        "2026-12-18T10:00:04 [S3] SALTATO  Ambiente Python\n",
        encoding="utf-8",
    )
    (logs / "qdrant.log").write_text("[S9] OK x\n", encoding="utf-8")
    r = api.get("/api/setup/status").json()
    assert r["log"] == "setup-20261218-100000.log" and r["disponibile"] is True
    assert r["passi"] == [
        {"id": "S1", "stato": "OK", "titolo": "Prerequisiti"},
        {"id": "S2", "stato": "OK", "titolo": "Cartelle"},
        {"id": "S3", "stato": "SALTATO", "titolo": "Ambiente Python"},
    ]
    assert datetime.fromisoformat(r["aggiornato_il"])


def test_u593_info_and_token(api):
    r = api.get("/api/info").json()
    assert r["versione"] == __version__ and r["licenza"] == "MIT" and r["cartella_dati"] == str(api.amb.home)
    assert r["percorsi"]["configurazione"] == str(home_mod.paths(api.amb.home).config)
    assert all(os.path.isabs(p) for p in r["percorsi"].values())
    anon = TestClient(api.app_, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False)
    for method, url in (("get", "/api/info"), ("get", "/api/doctor"), ("get", "/api/copilot"), ("get", "/api/qdrant"), ("post", "/api/qdrant/stop"), ("get", "/api/setup/status")):
        assert getattr(anon, method)(url).status_code == 401
