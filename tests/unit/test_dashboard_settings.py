"""T65 - settings API of the dashboard (U525…U549)."""

from __future__ import annotations

import json

import pytest
from starlette.testclient import TestClient

from limet2 import config as config_mod
from limet2 import home as home_mod
from limet2 import playground, registry, secrets as secrets_mod
from limet2.config_schema import PROJECT_SCHEMA, SCHEMA
from limet2.dashboard import api_settings
from limet2.dashboard import app as app_mod
from test_cerebro_cli import Ambiente, amb  # noqa: F401

TOKEN = "tok-" + "x" * 40
PORT = 8765
HEAD = {"X-Limet-Token": TOKEN}


@pytest.fixture
def api(amb):  # noqa: F811
    amb.progetto("p")
    app = app_mod.create_app(amb.home, TOKEN, PORT, routers=[api_settings.router])
    client = TestClient(app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False, headers=HEAD)
    client.amb = amb
    return client


def fields(resp):
    return {f["chiave"]: f for f in resp.json()["campi"]}


def test_u525_read_with_origin_and_default(api):
    f = fields(api.get("/api/settings/infrastruttura"))
    assert f["infra.ollama.model"]["valore"] == "embeddinggemma"
    assert f["infra.ollama.model"]["origine"] == "file"
    assert f["infra.ollama.dim"]["origine"] == "file"
    assert f["infra.qdrant.port"]["origine"] == "default"
    assert f["infra.qdrant.port"]["valore"] == f["infra.qdrant.port"]["predefinito"]


def test_u526_env_wins(api, monkeypatch):
    monkeypatch.setenv(config_mod.env_name("infra.ollama.model"), "altro")
    f = fields(api.get("/api/settings/infrastruttura"))["infra.ollama.model"]
    assert (f["origine"], f["valore"], f["variabile"]) == ("variabile", "altro", config_mod.env_name("infra.ollama.model"))
    r = api.put("/api/settings/infrastruttura", json={"valori": {"infra.ollama.model": "nuovo"}})
    assert any("prevale" in a for a in r.json()["avvisi"])


def test_u527_unknown_section_404(api):
    assert api.get("/api/settings/nope").status_code == 404
    assert api.get("/api/settings/database").status_code == 400  # needs ?project


def test_u528_exposed_fields_match_schema(api):
    exposed = set()
    for section in ("generale", "infrastruttura", "hook"):
        exposed |= set(fields(api.get(f"/api/settings/{section}")))
    assert exposed == {k for k, s in SCHEMA.items() if s.cfg_id in ("CFG-01", "CFG-02", "CFG-06")}
    for section in ("database", "repository"):
        exposed |= set(fields(api.get(f"/api/settings/{section}?project=p")))
    assert {k for k, s in PROJECT_SCHEMA.items() if s.cfg_id in ("CFG-04", "CFG-05")} <= exposed


def test_u529_write_changes_file_and_backs_up(api):
    r = api.put("/api/settings/infrastruttura", json={"valori": {"infra.qdrant.port": 6444}})
    body = r.json()
    assert r.status_code == 200 and body["scritto"] is True and body["backup"]
    assert body["differenze"] == [{"chiave": "infra.qdrant.port", "prima": SCHEMA["infra.qdrant.port"].default_value(), "dopo": 6444}]
    assert config_mod.file_values(api.amb.home)["infra.qdrant.port"] == 6444
    assert config_mod.file_values(api.amb.home)["infra.ollama.model"] == "embeddinggemma"
    assert len(api.get("/api/backups").json()["backup"]) == 1


def test_u529b_playground_owned_settings_cannot_be_redirected(api):
    main = api.amb.tmp / "main-home"
    main.mkdir()
    hashes = {"pg-shop": "a" * 64, "pg-lib": "b" * 64}
    manifest = playground.new_manifest(api.amb.home, main, "0.3.0", hashes)
    values = config_mod.defaults()
    values.update(
        {
            "general.playground": True,
            "general.dashboard.port": playground.DASHBOARD_PORT,
            "infra.qdrant.managed": True,
            "infra.qdrant.port": playground.QDRANT_PORT,
            "infra.qdrant.url": manifest.qdrant_url,
        }
    )
    config_mod.save(api.amb.home, values)
    ready = playground.transition_manifest(manifest, "ready", "ready")
    playground.save_manifest(api.amb.home, ready, main)

    infrastructure = fields(api.get("/api/settings/infrastruttura"))
    assert infrastructure["infra.qdrant.managed"]["sola_lettura"] is True
    assert infrastructure["infra.qdrant.port"]["sola_lettura"] is True
    assert infrastructure["infra.qdrant.url"]["sola_lettura"] is True
    general = fields(api.get("/api/settings/generale"))
    assert general["general.dashboard.port"]["sola_lettura"] is True
    before = config_mod.file_values(api.amb.home)
    for key, value in (
        ("infra.qdrant.managed", False),
        ("infra.qdrant.port", 6333),
        ("infra.qdrant.url", "http://127.0.0.1:6333"),
    ):
        response = api.put(
            "/api/settings/infrastruttura",
            json={"valori": {key: value}},
        )
        assert response.status_code == 422 and "sola lettura" in response.json()["causa"]
    imported = config_mod._render(
        {
            **before,
            "infra.qdrant.port": 6333,
            "infra.qdrant.url": "http://127.0.0.1:6333",
        }
    )
    response = api.post(
        "/api/config/import",
        json={"yaml": imported, "conferma": True},
    )
    assert response.status_code == 422
    assert config_mod.file_values(api.amb.home) == before


def test_u530_dry_run_writes_nothing(api):
    before = config_mod.file_values(api.amb.home)
    r = api.put("/api/settings/infrastruttura?dry_run=1", json={"valori": {"infra.qdrant.port": 6444}})
    assert r.json()["scritto"] is False and len(r.json()["differenze"]) == 1
    assert config_mod.file_values(api.amb.home) == before
    assert api.get("/api/backups").json()["backup"] == []


def test_u531_invalid_value_422_nothing_written(api):
    before = config_mod.file_values(api.amb.home)
    r = api.put("/api/settings/infrastruttura", json={"valori": {"infra.qdrant.port": 70000, "infra.ollama.dim": 16}})
    assert r.status_code == 422 and "infra.qdrant.port" in r.json()["causa"]
    assert config_mod.file_values(api.amb.home) == before
    assert api.get("/api/backups").json()["backup"] == []


def test_u532_wrong_type_unknown_and_empty(api):
    put = lambda v: api.put("/api/settings/infrastruttura", json={"valori": v})  # noqa: E731
    assert put({"infra.qdrant.port": "6333"}).status_code == 422
    assert put({"general.language": "it"}).status_code == 422  # key of another section
    assert put({"infra.nope": 1}).status_code == 422
    assert put({}).status_code == 422
    assert api.put("/api/settings/infrastruttura", json={"valori": [1]}).status_code == 422
    assert api.put("/api/settings/infrastruttura", content=b"{").status_code == 422


def test_u533_unchanged_value_is_not_written(api):
    r = api.put("/api/settings/infrastruttura", json={"valori": {"infra.ollama.dim": 8}})
    assert r.json()["scritto"] is False and r.json()["differenze"] == []
    assert api.get("/api/backups").json()["backup"] == []


def test_u534_reindex_and_restart_warnings(api):
    r = api.put("/api/settings/infrastruttura", json={"valori": {"infra.ollama.model": "altro"}}).json()
    assert "serve Re-index force" in r["avvisi"]
    restart_key = next(k for k, s in SCHEMA.items() if s.cfg_id == "CFG-02" and s.restart and s.type == "int")
    r = api.put("/api/settings/infrastruttura", json={"valori": {restart_key: SCHEMA[restart_key].default_value() + 1}}).json()
    assert r["riavvio"] == [restart_key]
    assert "serve Re-index force" not in r["avvisi"]


def test_u535_secret_never_returned_nor_written_by_settings(api):
    r = api.put("/api/settings/database?project=p", json={"valori": {"db.password": "x"}})
    assert r.status_code == 422
    f = fields(api.get("/api/settings/database?project=p"))["db.password"]
    assert f["impostato"] is False and "valore" not in f


def test_u536_secret_put_get_delete(api):
    key = "db.p.password"
    r = api.put(f"/api/secrets/{key}", json={"valore": "S3gr3to-unico"})
    assert r.status_code == 200 and r.json()["impostato"] is True
    assert "S3gr3to-unico" not in r.text
    assert secrets_mod.resolve_for_runtime(api.amb.home, key) == "S3gr3to-unico"
    page = api.get("/api/settings/database?project=p")
    assert page.json() and "S3gr3to-unico" not in page.text
    assert fields(page)["db.password"]["impostato"] is True
    assert api.delete(f"/api/secrets/{key}").json()["impostato"] is False
    assert secrets_mod.resolve_for_runtime(api.amb.home, key) is None


def test_u537_secret_invalid_requests(api):
    assert api.put("/api/secrets/db.zzz.password", json={"valore": "x"}).status_code == 422
    assert api.put("/api/secrets/general.language", json={"valore": "x"}).status_code == 422
    assert api.put("/api/secrets/db.p.password", json={"valore": ""}).status_code == 422
    assert api.put("/api/secrets/db.p.password", json={}).status_code == 422
    assert api.delete("/api/secrets/vcs.zzz.token").status_code == 422


def test_u538_project_section_writes_registry(api):
    r = api.put("/api/settings/database?project=p", json={"valori": {"db.host": "dbhost", "db.port": 5433}})
    assert r.status_code == 200 and r.json()["scritto"] is True
    entry = registry.load(api.amb.home)["p"]
    assert entry["db"]["host"] == "dbhost" and entry["db"]["port"] == 5433
    assert entry["name"] == "p"
    assert api.put("/api/settings/database?project=zzz", json={"valori": {"db.host": "h"}}).status_code == 404
    assert api.put("/api/settings/database?project=p", json={"valori": {"db.port": 0}}).status_code == 422
    assert registry.load(api.amb.home)["p"]["db"]["port"] == 5433


def test_u539_test_infrastructure_ok_and_ko(api):
    ok = api.post("/api/settings/infrastruttura/test").json()
    assert {r["id"] for r in ok["risultati"]} >= {"qdrant", "ollama"} or len(ok["risultati"]) == 2
    api.amb.scrivi_config("http://127.0.0.1:9")
    ko = api.post("/api/settings/infrastruttura/test").json()
    assert ko["ok"] is False


def test_u540_test_database_and_repository(api):
    r = api.post("/api/settings/repository/test?project=p").json()
    assert r["disponibile"] is True and r["ok"] is False and r["risultati"] == []
    assert api.post("/api/settings/generale/test").status_code == 400
    assert api.post("/api/settings/database/test").status_code == 400


def test_u541_export_has_no_secrets_and_roundtrips(api):
    api.put("/api/secrets/db.p.password", json={"valore": "S3gr3to-unico"})
    text = api.get("/api/config/export").text
    assert "S3gr3to-unico" not in text and "embeddinggemma" in text
    dry = api.post("/api/config/import", json={"yaml": text}).json()
    assert dry["differenze"] == [] and dry["scritto"] is False


def test_u542_import_preview_then_confirm(api):
    new = "infra:\n  ollama:\n    model: embeddinggemma\n    dim: 8\n  qdrant:\n    port: 6555\n"
    pre = api.post("/api/config/import", json={"yaml": new}).json()
    assert pre["scritto"] is False and pre["conferma_richiesta"] is True
    assert any(d["chiave"] == "infra.qdrant.port" for d in pre["differenze"])
    assert config_mod.file_values(api.amb.home).get("infra.qdrant.port") != 6555
    done = api.post("/api/config/import", json={"yaml": new, "conferma": True}).json()
    assert done["scritto"] is True
    assert config_mod.file_values(api.amb.home)["infra.qdrant.port"] == 6555


def test_u543_import_invalid(api):
    before = config_mod.file_values(api.amb.home)
    for body in ({"yaml": "infra:\n  qdrant:\n    port: 99999\n", "conferma": True}, {"yaml": "[1, 2"}, {"yaml": "- a"}, {}):
        assert api.post("/api/config/import", json=body).status_code == 422
    assert config_mod.file_values(api.amb.home) == before


def test_u544_import_rejects_secrets(api):
    secret = next((k for k, s in SCHEMA.items() if s.secret), None)
    if secret is None:
        pytest.skip("no global secret in the schema")
    assert api.post("/api/config/import", json={"yaml": config_mod._render({secret: "x"}), "conferma": True}).status_code == 422


def test_u545_backups_list_and_restore(api):
    api.put("/api/settings/infrastruttura", json={"valori": {"infra.qdrant.port": 6444}})
    backups = api.get("/api/backups").json()["backup"]
    assert len(backups) == 1 and backups[0]["byte"] > 0
    r = api.post(f"/api/backups/{backups[0]['id']}/restore")
    assert r.status_code == 200
    assert config_mod.file_values(api.amb.home).get("infra.qdrant.port") != 6444
    assert len(api.get("/api/backups").json()["backup"]) == 2  # restoring backs up too


def test_u546_restore_invalid_ids(api):
    assert api.post("/api/backups/config-20200101-000000.yaml/restore").status_code == 404
    for bad in ("..%2Fconfig.yaml", "x.yaml", "config-1.yaml"):
        assert api.post(f"/api/backups/{bad}/restore").status_code in (400, 404, 405)
    assert api.post("/api/backups/..%5Cconfig.yaml/restore").status_code in (400, 404, 405)


def test_u547_token_required(api):
    anon = TestClient(api.app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False)
    for method, url in (("get", "/api/settings/generale"), ("put", "/api/settings/generale"), ("put", "/api/secrets/db.p.password"), ("get", "/api/config/export"), ("get", "/api/backups")):
        assert getattr(anon, method)(url).status_code == 401


def test_u548_registry_update_validates(api):
    registry.update(api.amb.home, "p", {"db": {"host": "h"}})
    assert registry.load(api.amb.home)["p"]["db"]["host"] == "h"
    with pytest.raises(registry.RegistryError):
        registry.update(api.amb.home, "p", {"nope": 1})
    with pytest.raises(registry.RegistryError):
        registry.update(api.amb.home, "zzz", {"db": {"host": "h"}})
    assert registry.load(api.amb.home)["p"]["db"]["host"] == "h"


def test_u549_file_values_excludes_defaults_and_env(api, monkeypatch):
    monkeypatch.setenv(config_mod.env_name("infra.qdrant.port"), "7777")
    values = config_mod.file_values(api.amb.home)
    assert "infra.qdrant.port" not in values and values["infra.ollama.dim"] == 8
    assert json.dumps(values)


def test_u549b_playground_is_read_only(api):
    f = fields(api.get('/api/settings/generale'))['general.playground']
    assert f['sola_lettura'] is True
    r = api.put('/api/settings/generale', json={'valori': {'general.playground': True}})
    assert r.status_code == 422
    assert config_mod.file_values(api.amb.home).get('general.playground') is None

