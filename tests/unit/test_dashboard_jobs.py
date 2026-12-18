"""T67 - jobs and re-index API of the dashboard (U567…U581)."""

from __future__ import annotations

import os
import sys
import time

import pytest
from starlette.testclient import TestClient

from limet2 import ingest, jobs, registry
from limet2.dashboard import api_jobs
from limet2.dashboard import app as app_mod
from test_cerebro_cli import Ambiente, amb  # noqa: F401

TOKEN = "tok-" + "x" * 40
PORT = 8765
HEAD = {"X-Limet-Token": TOKEN}
SCRIPT = "import sys,time,os\nprint('ARGS', *sys.argv[1:], sep='\\n', flush=True)\ntime.sleep(float(os.environ.get('FAKE_SLEEP','0')))"


@pytest.fixture
def api(amb):  # noqa: F811
    amb.progetto("alfa")
    amb.progetto("beta")
    app = app_mod.create_app(amb.home, TOKEN, PORT, routers=[api_jobs.router])
    app.state.job_store = None
    app.state.sleep = "0"
    app.state.estimates = {}
    app.state.estimator_calls = []

    def command(args):
        return [sys.executable, "-c", SCRIPT, *args], dict(os.environ, FAKE_SLEEP=app.state.sleep)

    def estimator(home, config, slug, force):
        app.state.estimator_calls.append((slug, force, config))
        return app.state.estimates.get(slug, ingest.Estimate(10, 5.0, 1, "manifest"))

    app.state.job_command = command
    app.state.estimator = estimator
    client = TestClient(app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False, headers=HEAD)
    client.amb, client.app_ = amb, app
    yield client
    store = app.state.job_store
    for job in store.list() if store else []:
        if job["stato"] in jobs.ACTIVE:
            try:
                store.cancel(job["id"])
            except (jobs.JobError, OSError):
                pass


def wait_done(api, job_id, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        job = api.get(f"/api/jobs/{job_id}").json()
        if job["stato"] not in jobs.ACTIVE:
            return job
        time.sleep(0.1)
    raise AssertionError("job still running")


def test_u567_init_starts_job_with_args(api):
    root = api.amb.tmp / "nuovo"
    root.mkdir()
    r = api.post("/api/init", json={"name": "Nuovo Uno", "root": str(root), "docs": ["d1", "d2"], "graphify": True, "analyze": True})
    assert r.status_code == 201 and r.json()["tipo"] == "init" and r.json()["progetto"] == "nuovo_uno"
    done = wait_done(api, r.json()["id"])
    log = api.get(f"/api/jobs/{done['id']}/log").json()["testo"]
    for part in ("init", "Nuovo Uno", "--root", str(root), "--docs", "d1", "d2", "--graphify", "--analyze"):
        assert part in log


def test_u568_init_validation(api):
    root = str(api.amb.tmp)
    for body in (
        {"root": root},
        {"name": "x"},
        {"name": "x", "root": "relativo"},
        {"name": "x", "root": str(api.amb.tmp / "manca")},
        {"name": "x", "root": root, "docs": "docs"},
        {"name": "x", "root": root, "graphify": "si"},
        {"name": "   ", "root": root},
    ):
        assert api.post("/api/init", json=body).status_code == 422, body
    assert api.post("/api/init", json={"name": "alfa", "root": root}).status_code == 409
    assert api.get("/api/jobs").json()["job"] == []


def test_u569_estimate_with_and_without_rate(api):
    api.app_.state.estimates["alfa"] = ingest.Estimate(500, 10.0, 1, "manifest")
    api.app_.state.estimates["beta"] = ingest.Estimate(40, None, None, "sconosciuta")
    a = api.get("/api/estimate", params={"project": "alfa"}).json()
    assert (a["chunk"], a["minuti"], a["stimabile"], a["serve_conferma"]) == (500, 1, True, False)
    b = api.get("/api/estimate", params={"project": "beta"}).json()
    assert (b["minuti"], b["stimabile"], b["fonte"]) == (None, False, "sconosciuta")
    assert api.app_.state.estimator_calls[0][:2] == ("alfa", True)


def test_u570_estimate_errors(api):
    assert api.get("/api/estimate").status_code == 400
    assert api.get("/api/estimate", params={"project": "zzz"}).status_code == 404

    def broken(home, config, slug, force):
        raise ingest.IngestError("Qdrant: giù")

    api.app_.state.estimator = broken
    r = api.get("/api/estimate", params={"project": "alfa"})
    assert r.status_code == 503 and "Qdrant" in r.json()["causa"]


def test_u571_estimate_uses_project_infra(api):
    registry.update(api.amb.home, "alfa", {"infra.ollama.model": "modello-alfa"})
    api.get("/api/estimate", params={"project": "alfa"})
    api.get("/api/estimate", params={"project": "beta"})
    configs = {slug: cfg for slug, _, cfg in api.app_.state.estimator_calls}
    assert configs["alfa"]["infra.ollama.model"] == "modello-alfa"
    assert configs["beta"]["infra.ollama.model"] == "embeddinggemma"


def test_u572_reindex_incremental_one_project_no_estimate(api):
    r = api.post("/api/reindex", json={"project": "alfa"})
    body = r.json()
    assert r.status_code == 200 and [j["progetto"] for j in body["avviati"]] == ["alfa"] and body["rifiutati"] == []
    assert api.app_.state.estimator_calls == []
    log = api.get(f"/api/jobs/{wait_done(api, body['avviati'][0]['id'])['id']}/log").json()["testo"]
    assert "--project" in log and "alfa" in log and "incremental" in log


def test_u573_reindex_all_one_job_per_project(api):
    body = api.post("/api/reindex", json={"mode": "incremental"}).json()
    assert sorted(j["progetto"] for j in body["avviati"]) == ["alfa", "beta"]
    assert len({j["id"] for j in body["avviati"]}) == 2


def test_u574_reindex_busy_is_409_only_for_that_project(api):
    api.app_.state.sleep = "30"
    first = api.post("/api/reindex", json={"project": "alfa"}).json()["avviati"][0]
    again = api.post("/api/reindex", json={"project": "alfa"})
    assert again.status_code == 409 and first["id"] in again.json()["causa"]
    both = api.post("/api/reindex", json={}).json()
    assert [j["progetto"] for j in both["avviati"]] == ["beta"]
    assert [r["progetto"] for r in both["rifiutati"]] == ["alfa"]


def test_u575_reindex_validation(api):
    assert api.post("/api/reindex", json={"mode": "tutto"}).status_code == 422
    assert api.post("/api/reindex", json={"project": "zzz"}).status_code == 404
    assert api.post("/api/reindex", json={"project": "alfa", "confirm": "si", "mode": "force"}).status_code == 422
    assert api.post("/api/reindex", content=b"[").status_code == 422
    assert api.get("/api/jobs").json()["job"] == []


def test_u576_force_over_threshold_needs_confirm(api):
    api.app_.state.estimates["alfa"] = ingest.Estimate(9000, 1.0, 999, "manifest")
    r = api.post("/api/reindex", json={"project": "alfa", "mode": "force"}).json()
    assert r["conferma_richiesta"] is True and r["avviati"] == [] and r["stime"][0]["minuti"] == 999
    assert api.get("/api/jobs").json()["job"] == []
    ok = api.post("/api/reindex", json={"project": "alfa", "mode": "force", "confirm": True}).json()
    assert ok["conferma_richiesta"] is False and len(ok["avviati"]) == 1


def test_u577_unknown_rate_threshold_and_clean_mode(api):
    api.app_.state.estimates["alfa"] = ingest.Estimate(5000, None, None, "sconosciuta")
    assert api.post("/api/reindex", json={"project": "alfa", "mode": "clean"}).json()["conferma_richiesta"] is True
    api.app_.state.estimates["alfa"] = ingest.Estimate(900, None, None, "sconosciuta")
    r = api.post("/api/reindex", json={"project": "alfa", "mode": "clean"}).json()
    assert r["conferma_richiesta"] is False
    log = api.get(f"/api/jobs/{wait_done(api, r['avviati'][0]['id'])['id']}/log").json()["testo"]
    assert "clean" in log


def test_u578_force_estimate_failure(api):
    def broken(home, config, slug, force):
        raise ingest.IngestError("giù")

    api.app_.state.estimator = broken
    assert api.post("/api/reindex", json={"project": "alfa", "mode": "force"}).status_code == 503
    body = api.post("/api/reindex", json={"mode": "force"}).json()
    assert body["avviati"] == [] and len(body["rifiutati"]) == 2
    assert api.get("/api/jobs").json()["job"] == []


def test_u579_graphify_and_pull_jobs(api):
    g = api.post("/api/graphify", json={"project": "alfa"})
    assert g.status_code == 201 and g.json()["tipo"] == "graphify"
    assert api.post("/api/graphify", json={"project": "zzz"}).status_code == 404
    p = api.post("/api/ollama/pull", json={"model": "mio-modello:1"})
    assert p.status_code == 201 and p.json()["progetto"] is None
    assert "mio-modello:1" in api.get(f"/api/jobs/{wait_done(api, p.json()['id'])['id']}/log").json()["testo"]
    default = api.post("/api/ollama/pull", json={})
    assert default.status_code == 409 or "embeddinggemma" in api.get(f"/api/jobs/{wait_done(api, default.json()['id'])['id']}/log").json()["testo"]
    for bad in ("", "a b", "-x", "x;y", 5):
        assert api.post("/api/ollama/pull", json={"model": bad}).status_code == 422, bad


def test_u580_list_get_log_with_offset(api):
    jid = api.post("/api/reindex", json={"project": "alfa"}).json()["avviati"][0]["id"]
    wait_done(api, jid)
    assert [j["id"] for j in api.get("/api/jobs").json()["job"]] == [jid]
    first = api.get(f"/api/jobs/{jid}/log").json()
    assert "ARGS" in first["testo"] and first["offset"] > 0
    assert api.get(f"/api/jobs/{jid}/log", params={"offset": first["offset"]}).json() == {"testo": "", "offset": first["offset"]}
    assert api.get(f"/api/jobs/{jid}/log", params={"offset": 5}).json()["testo"] == first["testo"][5:]
    assert api.get(f"/api/jobs/{jid}/log", params={"offset": -1}).status_code == 422
    assert api.get(f"/api/jobs/{jid}/log", params={"offset": "x"}).status_code == 422
    assert api.get("/api/jobs/20200101-000000-aaaaaa").status_code == 404
    assert api.get("/api/jobs/non-un-id/log").status_code == 404
    assert wait_done(api, jid)["stato"] == "ok"


def test_u581_cancel_and_token(api):
    api.app_.state.sleep = "30"
    jid = api.post("/api/reindex", json={"project": "alfa"}).json()["avviati"][0]["id"]
    r = api.post(f"/api/jobs/{jid}/cancel")
    assert r.status_code == 200 and r.json()["stato"] == "annullato"
    assert api.post(f"/api/jobs/{jid}/cancel").status_code == 409
    assert api.post("/api/jobs/20200101-000000-aaaaaa/cancel").status_code == 404
    assert api.post("/api/reindex", json={"project": "alfa"}).status_code == 200  # lock released
    anon = TestClient(api.app, base_url=f"http://127.0.0.1:{PORT}", raise_server_exceptions=False)
    for method, url in (("get", "/api/jobs"), ("post", "/api/reindex"), ("post", "/api/init"), ("get", "/api/estimate"), ("post", f"/api/jobs/{jid}/cancel")):
        assert getattr(anon, method)(url).status_code == 401


def test_u576b_threshold_boundary(api):
    api.app_.state.estimates['alfa'] = ingest.Estimate(100, 1.0, 10, 'manifest')
    assert api.get('/api/estimate', params={'project': 'alfa'}).json()['serve_conferma'] is False
    api.app_.state.estimates['alfa'] = ingest.Estimate(100, 1.0, 11, 'manifest')
    assert api.get('/api/estimate', params={'project': 'alfa'}).json()['serve_conferma'] is True

