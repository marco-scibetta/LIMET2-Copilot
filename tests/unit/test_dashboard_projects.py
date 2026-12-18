"""T66 - projects API of the dashboard (U550…U566)."""

from __future__ import annotations

import os

import pytest
from starlette.testclient import TestClient

from limet2 import config as config_mod
from limet2 import graph, qdrant, registry
from limet2.dashboard import api_projects
from limet2.dashboard import app as app_mod
from test_cerebro_cli import Ambiente, amb  # noqa: F401

TOKEN = "tok-" + "x" * 40
PORT = 8765
HEAD = {"X-Limet-Token": TOKEN}


@pytest.fixture
def api(amb):  # noqa: F811
    amb.progetto("alfa")
    app = app_mod.create_app(amb.home, TOKEN, PORT, routers=[api_projects.router])
    app.state.opened = []
    app.state.folder_opener = app.state.opened.append
    client = TestClient(app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False, headers=HEAD)
    client.amb = amb
    return client


def fill(amb, slug, n):
    client = qdrant.Client(amb.qdrant.url)
    collection = qdrant.collection_name(slug)
    client.ensure_collection(collection, 8)
    client.upsert(collection, [{"id": i + 1, "vector": [0.1] * 8, "payload": {"source": "a.md"}} for i in range(n)])


def test_u550_list_shape_and_chunks(api):
    fill(api.amb, "alfa", 3)
    row = api.get("/api/projects").json()["progetti"][0]
    assert row["slug"] == "alfa" and row["chunk"] == 3 and row["analyze"] is False
    assert row["root_esiste"] is True and row["docs"] == ["docs"] and row["collegati"] == []
    assert row["collection"] == qdrant.collection_name("alfa") and row["grafo"] == {"presente": False, "aggiornato_il": None}


def test_u551_list_without_collection_or_qdrant(api):
    assert api.get("/api/projects").json()["progetti"][0]["chunk"] is None
    api.amb.scrivi_config("http://127.0.0.1:9", "")
    cfg = config_mod.file_values(api.amb.home)
    config_mod.save(api.amb.home, {**cfg, "infra.qdrant.url": "http://127.0.0.1:9"})
    assert api.get("/api/projects").json()["progetti"][0]["chunk"] is None


def test_u552_analyze_and_graph_marker_in_list(api):
    registry.update(api.amb.home, "alfa", {"analyze": True})
    graph.write_marker(api.amb.home, "alfa", "1.2.3", api.amb.tmp / "g.json")
    row = api.get("/api/projects").json()["progetti"][0]
    assert row["analyze"] is True and row["grafo"]["presente"] is True and row["grafo"]["aggiornato_il"]


def test_u553_register_default_docs_and_duplicate(api):
    root = api.amb.tmp / "beta"
    (root / "docs").mkdir(parents=True)
    r = api.post("/api/projects", json={"name": "Beta Uno", "root": str(root)})
    assert r.status_code == 201 and r.json()["slug"] == "beta_uno" and r.json()["docs"] == ["docs"]
    assert registry.load(api.amb.home)["beta_uno"]["root"] == str(root)
    again = api.post("/api/projects", json={"name": "Beta Uno", "root": str(root)})
    assert again.status_code == 409 and "duplicato" in again.json()["causa"]
    assert len(registry.load(api.amb.home)) == 2


def test_u554_register_without_docs_folder(api):
    root = api.amb.tmp / "nodocs"
    root.mkdir()
    r = api.post("/api/projects", json={"name": "nodocs", "root": str(root)})
    assert r.status_code == 201 and r.json()["docs"] == []


def test_u555_register_invalid(api):
    before = registry.load(api.amb.home)
    for body in (
        {"name": "x"},
        {"root": str(api.amb.tmp)},
        {"name": "x", "root": "relativo/percorso"},
        {"name": "x", "root": str(api.amb.tmp / "manca")},
        {"name": "!!!", "root": str(api.amb.tmp)},
        {"name": "x", "root": str(api.amb.tmp), "linked": ["zzz"]},
        {"name": "x", "root": str(api.amb.tmp), "db.host": "h"},
        {"name": "x", "root": str(api.amb.tmp), "docs": "docs"},
    ):
        assert api.post("/api/projects", json=body).status_code == 422, body
    assert api.post("/api/projects", content=b"[").status_code == 422
    assert registry.load(api.amb.home) == before


def test_u556_register_with_link(api):
    root = api.amb.tmp / "gamma"
    root.mkdir()
    assert api.post("/api/projects", json={"name": "gamma", "root": str(root), "linked": ["alfa"]}).status_code == 201
    assert registry.load(api.amb.home)["gamma"]["linked"] == ["alfa"]


def test_u557_put_links_and_unlinks(api):
    api.amb.progetto("beta")
    assert api.put("/api/projects/alfa", json={"valori": {"linked": ["beta"]}}).status_code == 200
    assert registry.load(api.amb.home)["alfa"]["linked"] == ["beta"]
    assert api.put("/api/projects/alfa", json={"valori": {"linked": []}}).status_code == 200
    assert not registry.load(api.amb.home)["alfa"].get("linked")


def test_u558_put_invalid(api):
    before = registry.load(api.amb.home)
    cases = [
        ("alfa", {"linked": ["alfa"]}, 422),
        ("alfa", {"linked": ["zzz"]}, 422),
        ("alfa", {"analyze": "si"}, 422),
        ("alfa", {"name": "altro"}, 422),
        ("alfa", {"db.password": "x"}, 422),
        ("alfa", {"nope": 1}, 422),
        ("alfa", {}, 422),
        ("zzz", {"analyze": True}, 404),
    ]
    for slug, values, status in cases:
        assert api.put(f"/api/projects/{slug}", json={"valori": values}).status_code == status, values
    assert registry.load(api.amb.home) == before


def test_u559_put_analyze_flag(api):
    api.put("/api/projects/alfa", json={"valori": {"analyze": True}})
    assert api.get("/api/projects").json()["progetti"][0]["analyze"] is True
    assert registry.load(api.amb.home)["alfa"]["name"] == "alfa"


def test_u560_delete_keeps_collection_and_unlinks(api):
    api.amb.progetto("beta", linked=("alfa",))
    fill(api.amb, "alfa", 2)
    r = api.delete("/api/projects/alfa")
    assert r.status_code == 200 and r.json()["collection_conservata"] == qdrant.collection_name("alfa")
    assert "alfa" not in registry.load(api.amb.home)
    assert not registry.load(api.amb.home)["beta"].get("linked")
    assert qdrant.Client(api.amb.qdrant.url).count(qdrant.collection_name("alfa")) == 2
    assert api.delete("/api/projects/alfa").status_code == 404


def test_u561_effective_infra_per_project(api):
    api.amb.progetto("beta")
    registry.update(api.amb.home, "beta", {"infra.ollama.model": "modello-beta"})
    beta = api.get("/api/projects/beta/effective").json()["infrastruttura"]
    alfa = api.get("/api/projects/alfa/effective").json()["infrastruttura"]
    assert beta["infra.ollama.model"] == {"valore": "modello-beta", "origine": "progetto"}
    assert alfa["infra.ollama.model"] == {"valore": "embeddinggemma", "origine": "globale"}
    assert api.get("/api/projects/zzz/effective").status_code == 404


def test_u562_count_uses_project_qdrant_override(api):
    fill(api.amb, "alfa", 2)
    registry.update(api.amb.home, "alfa", {"infra.qdrant.url": "http://127.0.0.1:9"})
    assert api.get("/api/projects").json()["progetti"][0]["chunk"] is None


def test_u563_browse_lists_only_folders(api):
    base = api.amb.tmp / "nav"
    (base / "b_dir").mkdir(parents=True)
    (base / "A_dir").mkdir()
    (base / "file.txt").write_text("x", encoding="utf-8")
    r = api.get("/api/fs/browse", params={"path": str(base)}).json()
    assert [c["nome"] for c in r["cartelle"]] == ["A_dir", "b_dir"]
    assert r["percorso"] == str(base) and r["superiore"] == str(base.parent)
    assert all(os.path.isdir(c["percorso"]) for c in r["cartelle"])


def test_u564_browse_errors_and_roots(api):
    base = api.amb.tmp / "nav"
    base.mkdir()
    (base / "f.txt").write_text("x", encoding="utf-8")
    for bad in (str(base / "manca"), str(base / "f.txt"), "relativo", "."):
        assert api.get("/api/fs/browse", params={"path": bad}).status_code == 400
    assert api.get("/api/fs/browse").json()["cartelle"]
    anon = TestClient(api.app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False)
    assert anon.get("/api/fs/browse").status_code == 401


def test_u565_open_folder_registered_only(api):
    root = str(api.amb.tmp / "root_alfa")
    r = api.post("/api/open-folder", json={"percorso": root})
    assert r.json() == {"aperta": True, "percorso": root} and api.app.state.opened == [root]
    other = str(api.amb.tmp)
    assert api.post("/api/open-folder", json={"percorso": other}).status_code == 400
    assert api.post("/api/open-folder", json={"percorso": root + os.sep + ".." }).status_code == 400
    assert api.post("/api/open-folder", json={}).status_code == 422
    assert api.app.state.opened == [root]


def test_u566_open_folder_failure_returns_path(api):
    def boom(path):
        raise OSError("no file manager")

    api.app.state.folder_opener = boom
    root = str(api.amb.tmp / "root_alfa")
    r = api.post("/api/open-folder", json={"percorso": root})
    assert r.status_code == 200 and r.json() == {"aperta": False, "percorso": root}
