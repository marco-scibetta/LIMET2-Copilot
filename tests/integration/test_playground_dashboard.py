"""Integration of generated docs and Playground lifecycle in the real app."""

from __future__ import annotations

import os
import sys

import pytest
from starlette.testclient import TestClient

from limet2 import jobs, playground as pg
from limet2.dashboard import api_docs, api_jobs, api_playground
from limet2.dashboard import app as app_mod

TOKEN = "tok-" + "x" * 40
PORT = 8771
AUTH = {"X-Limet-Token": TOKEN}


@pytest.fixture
def web(tmp_path, monkeypatch):
    user = tmp_path / "user"
    main = user / ".limet2-copilot"
    target = user / ".limet2-copilot-playground"
    main.mkdir(parents=True)
    monkeypatch.setattr(pg, "default_home", lambda: target)
    monkeypatch.setattr(api_playground.playground, "default_home", lambda: target)
    app = app_mod.create_app(
        main,
        TOKEN,
        PORT,
        static_dir=tmp_path / "dist-missing",
        routers=[api_docs.router, api_playground.router, api_jobs.router],
    )
    app.state.playground_command = lambda action, body: [
        sys.executable,
        "-c",
        f"print('{action}')",
    ]
    app.state.playground_env = lambda: dict(os.environ)
    client = TestClient(
        app,
        base_url=f"http://127.0.0.1:{PORT}",
        headers=AUTH,
        raise_server_exceptions=False,
    )
    return target, app, client


def test_i02_docs_and_playground_share_the_real_dashboard_contract(web):
    target, app, client = web
    document = client.get("/api/docs/manuale/index")
    assert client.get("/api/docs/manuale/en/index").status_code == 200
    assert document.status_code == 200
    assert document.json()["title"] == "Manuale d'uso"
    assert document.json()["html"]
    assert "#/documentazione/guide/" in client.get(
        "/api/docs/manuale/01-concetti",
        headers=AUTH,
    ).text

    status = client.get("/api/playground").json()
    assert status["state"] == "not_initialized"
    assert status["target"] == str(target)
    assert status["ports"] == {"qdrant": 6434, "dashboard": 8788}
    assert len(status["exercises"]) == 6

    started = client.post(
        "/api/playground/init",
        json={"confirm_model_download": True},
    )
    assert started.status_code == 201
    job = started.json()["job"]
    assert job["tipo"] == "playground"
    store = app.state.job_store
    assert store.wait(job["id"], 10)["stato"] == jobs.OK

    page = client.get("/", headers={})
    assert page.headers["content-security-policy"]
