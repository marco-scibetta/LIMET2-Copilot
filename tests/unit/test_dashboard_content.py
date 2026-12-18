"""T69 - content API of the dashboard: search, artifacts, cycle, sessions (U594…U608)."""

from __future__ import annotations

import json
import os

import pytest
from starlette.testclient import TestClient

from limet2 import status
from limet2.dashboard import api_content
from limet2.dashboard import app as app_mod
from test_mcp_cerebro import Ambiente, amb, paragrafo, senza_attese  # noqa: F401

TOKEN = "tok-" + "x" * 40
PORT = 8765


def make_client(amb, token=True):
    app = app_mod.create_app(amb.home, TOKEN, PORT, routers=[api_content.router])
    app.state.ensure_running = amb.avvio
    headers = {"X-Limet-Token": TOKEN} if token else {}
    client = TestClient(app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False, headers=headers)
    client.app_ = app
    return client


@pytest.fixture
def api(amb):  # noqa: F811
    amb.progetto("alfa")
    client = make_client(amb)
    client.amb = amb
    return client


def find(api, query, **kw):
    return api.post("/api/search", json={"query": query, "project": "alfa", **kw})


def write(root, relative, text="x"):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def test_u594_search_maps_results(api):
    r = find(api, paragrafo(2, "alfa"))
    assert r.status_code == 200
    data = r.json()
    assert data["progetto"] == "alfa" and data["errori"] == []
    scores = [x["punteggio"] for x in data["risultati"]]
    assert scores and scores == sorted(scores, reverse=True)
    first = data["risultati"][0]
    assert set(first) == {"punteggio", "testo", "fonte", "titolo", "chunk", "totale", "progetto"}
    assert first["progetto"] == "alfa" and "alfa2" in first["testo"]
    assert len(find(api, paragrafo(2, "alfa"), limite=2).json()["risultati"]) == 2


def test_u595_search_limit_range(api):
    for bad in (0, 21, "3", True, 2.5):
        assert find(api, "alfa0", limite=bad).status_code == 422
    assert find(api, "alfa0", limite=1).status_code == 200
    assert find(api, "alfa0", limite=20).status_code == 200


def test_u596_search_invalid_body(api):
    for body in ({"project": "alfa"}, {"query": "  ", "project": "alfa"}, {"query": 3, "project": "alfa"}):
        assert api.post("/api/search", json=body).status_code == 422
    assert find(api, "x", ambito="altro").status_code == 422
    assert find(api, "x", collegati="si").status_code == 422
    assert api.post("/api/search", json=["x"]).status_code == 422
    assert api.post("/api/search", json={"query": "x", "project": "zzz"}).status_code == 404
    assert api.post("/api/search", json={"query": "x"}).status_code == 404


def test_u597_search_linked_projects(amb):
    amb.progetto("beta")
    amb.progetto("alfa", linked=("beta",))
    api = make_client(amb)
    both = {x["progetto"] for x in find(api, paragrafo(1, "beta"), limite=20).json()["risultati"]}
    assert both == {"alfa", "beta"}
    only = {x["progetto"] for x in find(api, paragrafo(1, "beta"), limite=20, collegati=False).json()["risultati"]}
    assert only == {"alfa"}


def test_u598_search_missing_linked_collection_reported_apart(amb):
    amb.progetto("beta", indicizza=False)
    amb.progetto("alfa", linked=("beta",))
    data = find(make_client(amb), paragrafo(1, "alfa")).json()
    assert {x["progetto"] for x in data["risultati"]} == {"alfa"}
    assert [e["progetto"] for e in data["errori"]] == ["beta"] and data["errori"][0]["errore"]


def test_u599_search_unavailable_is_503(amb):
    amb.progetto("alfa", indicizza=False)
    r = find(make_client(amb), "alfa0")
    assert r.status_code == 503 and r.json()["causa"]


def test_u600_search_artifacts(api):
    root = api.amb.root["alfa"]
    write(root, "limet/archive/0001-uno/TASK_LIST.md", "# Elenco\nIl Cobra è qui\n")
    write(root, "limet/changes/0000-zero/ARCHIVE_ENTRY.md", "niente\n")
    write(root, "limet/changes/0000-zero/cobra-note.md", "altro\n")
    write(root, "docs/cobra.md", "fuori dagli artefatti\n")
    r = api.post("/api/search", json={"query": "COBRA", "project": "alfa", "ambito": "artefatti"}).json()
    assert [x["file"] for x in r["risultati"]] == ["limet/changes/0000-zero/cobra-note.md", "limet/archive/0001-uno/TASK_LIST.md"]
    text_hit = r["risultati"][1]
    assert text_hit["riga"] == 2 and "Cobra" in text_hit["estratto"] and text_hit["nel_nome"] is False
    one = api.post("/api/search", json={"query": "cobra", "project": "alfa", "ambito": "artefatti", "limite": 1}).json()
    assert len(one["risultati"]) == 1
    none = api.post("/api/search", json={"query": "zzzz", "project": "alfa", "ambito": "artefatti"}).json()
    assert none["risultati"] == []


def test_u601_artifacts_tree(api):
    root = api.amb.root["alfa"]
    for name in ("CHANGE_PROPOSAL.md", "SPEC-x.md", "TEST_PLAN.md", "NOTE.md"):
        write(root, f"limet/changes/0005-demo/{name}")
    write(root, "limet/changes/0005-demo/TASK_LIST.md", "| id | titolo | stato |\n|---|---|---|\n| T1 | a | done |\n| T2 | b | pending |\n")
    write(root, "limet/archive/0004-old/ARCHIVE_ENTRY.md")
    tree = api.get("/api/artifacts", params={"project": "alfa"}).json()["cicli"]
    active = next(c for c in tree if c["id"] == "0005-demo")
    assert active["stato"] == "attivo" and active["mancanti"] == ["DESIGN.md"]
    assert active["avanzamento"] == {"fatti": 1, "totale": 2}
    docs = {d["nome"]: d for d in active["documenti"]}
    assert docs["SPEC-x.md"]["presente"] and docs["SPEC-x.md"]["atteso"]
    assert docs["DESIGN.md"]["presente"] is False
    assert docs["NOTE.md"] == {"nome": "NOTE.md", "presente": True, "atteso": False}
    old = next(c for c in tree if c["id"] == "0004-old")
    assert old["stato"] == "archiviato" and old["mancanti"] == ["TASK_LIST.md"] and old["avanzamento"] is None


def test_u602_artifacts_without_limet(api):
    assert api.get("/api/artifacts", params={"project": "alfa"}).json()["cicli"] == []
    assert api.get("/api/artifacts", params={"project": "zzz"}).status_code == 404
    assert api.get("/api/artifacts").status_code == 404


def test_u603_artifact_file_read(api):
    write(api.amb.root["alfa"], "limet/changes/0005-demo/DESIGN.md", "# Titolo è\n")
    for name in ("limet/changes/0005-demo/DESIGN.md", "limet\\changes\\0005-demo\\DESIGN.md"):
        r = api.get("/api/artifacts", params={"project": "alfa", "file": name})
        assert r.status_code == 200
        assert r.json() == {"file": "limet/changes/0005-demo/DESIGN.md", "contenuto": "# Titolo è\n"}


def test_u604_artifact_file_confined(api):
    root = api.amb.root["alfa"]
    write(root, "limet/ROADMAP.md")
    write(root, "docs/a2.md")
    (root.parent / "segreto.md").write_text("s", encoding="utf-8")
    bad = [
        "../../x.md", "../segreto.md", "limet/changes/../../../segreto.md", str(root.parent / "segreto.md"),
        "C:\\Windows\\win.ini", "/etc/passwd", "\\\\host\\share\\a.md", "limet/ROADMAP.md", "docs/a2.md",
        "limet/changes/0005-demo/a.txt", "limet/changes", "", "a\x00.md",
    ]  # fmt: skip
    for name in bad:
        r = api.get("/api/artifacts", params={"project": "alfa", "file": name})
        assert r.status_code == 400, name


def test_u605_artifact_symlink_escape(api, tmp_path):
    root = api.amb.root["alfa"]
    outside = tmp_path / "fuori"
    outside.mkdir()
    (outside / "s.md").write_text("segreto", encoding="utf-8")
    (root / "limet" / "changes").mkdir(parents=True)
    try:
        os.symlink(outside, root / "limet" / "changes" / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink non disponibile")
    assert api.get("/api/artifacts", params={"project": "alfa", "file": "limet/changes/link/s.md"}).status_code == 400


def test_u606_artifact_missing_and_unreadable(api):
    root = api.amb.root["alfa"]
    r = api.get("/api/artifacts", params={"project": "alfa", "file": "limet/changes/0/NO.md"})
    assert r.status_code == 404
    path = write(root, "limet/changes/0/BIN.md")
    path.write_bytes(b"\xff\xfe\x00bad")
    assert api.get("/api/artifacts", params={"project": "alfa", "file": "limet/changes/0/BIN.md"}).status_code == 422


def test_u607_cycle_is_status_json(api):
    root = api.amb.root["alfa"]
    write(root, "limet/changes/0005-demo/TASK_LIST.md", "| id | titolo | stato |\n|---|---|---|\n| T1 | a | in_progress |\n")
    r = api.get("/api/cycle", params={"project": "alfa"})
    assert r.status_code == 200
    assert r.json() == json.loads(json.dumps(status.collect(root, api.amb.home)))
    assert r.json()["cycles"][0]["in_progress"]["id"] == "T1"
    assert api.get("/api/cycle", params={"project": "zzz"}).status_code == 404


def sessions_run(payload, code=0):
    def run(argv, timeout):
        assert argv == ["copilot", "sessions", "list", "--json"]
        return code, payload if isinstance(payload, str) else json.dumps(payload)

    return run


def test_u608_sessions_filtered_limited_and_minimal(api):
    root = str(api.amb.root["alfa"])
    items = [
        {"resumeId": f"id{n:02d}", "name": f"s{n}", "modifiedAt": f"2026-12-{n + 1:02d}T10:00:00Z", "cwd": root, "branch": "main", "taskId": "t", "repository": "o/n"}
        for n in range(12)
    ]
    items.append({"resumeId": "altro", "name": "x", "modifiedAt": "2027-01-01T00:00:00Z", "cwd": root + "-gemello", "branch": None})
    items.append({"resumeId": "sub", "name": "y", "modifiedAt": "2026-01-01T00:00:00Z", "cwd": os.path.join(root, "sub"), "branch": None})
    api.app_.state.context_overrides = {"run": sessions_run({"sessions": items})}
    data = api.get("/api/sessions", params={"project": "alfa"}).json()
    assert data["disponibile"] is True and len(data["sessioni"]) == 10
    assert [s["resumeId"] for s in data["sessioni"]] == [f"id{n:02d}" for n in range(11, 1, -1)]
    assert set(data["sessioni"][0]) == {"resumeId", "name", "modifiedAt", "cwd", "branch"}
    assert "altro" not in json.dumps(data) and api.get("/api/sessions", params={"project": "zzz"}).status_code == 404


@pytest.mark.parametrize(
    "payload,code",
    [("{}", 1), ('{"sessions": []}', 1), ("non json", 0), ("[]", 0), ('{"sessions": 3}', 0), ('{"sessions": [{"name": "x"}]}', 0), ('{"sessions": ["a"]}', 0)],
)
def test_u608b_sessions_unavailable(api, payload, code):
    api.app_.state.context_overrides = {"run": sessions_run(payload, code)}
    assert api.get("/api/sessions", params={"project": "alfa"}).json() == {"disponibile": False, "sessioni": []}


def test_u608c_token_required(amb):
    amb.progetto("alfa")
    anon = make_client(amb, token=False)
    assert anon.post("/api/search", json={"query": "x", "project": "alfa"}).status_code == 401
    for url in ("/api/artifacts", "/api/cycle", "/api/sessions"):
        assert anon.get(url, params={"project": "alfa"}).status_code == 401
