"""Playground API, confirmations and lifecycle jobs (T136, U975-U978)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from limet2 import jobs, playground as pg, registry
from limet2.dashboard import api_jobs, api_playground
from limet2.dashboard import app as app_mod

TOKEN = "tok-" + "x" * 40
PORT = 8768
AUTH = {"X-Limet-Token": TOKEN}


@pytest.fixture
def layout(tmp_path, monkeypatch):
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
        routers=[api_playground.router, api_jobs.router],
        static_dir=tmp_path / "nodist",
    )
    client = TestClient(
        app,
        base_url=f"http://127.0.0.1:{PORT}",
        headers=AUTH,
        raise_server_exceptions=False,
    )
    return user, main, target, app, client


def ready_manifest(layout):
    _, main, target, _, _ = layout
    manifest = pg.new_manifest(
        target,
        main,
        "0.3.0",
        {"pg-shop": "a" * 64, "pg-lib": "b" * 64},
    )
    ready = pg.transition_manifest(manifest, "ready", "ready")
    pg.save_manifest(target, ready, main)
    workspace = target / "workspace"
    for folder in ("pg-shop", "pg-lib"):
        (workspace / folder / "docs").mkdir(parents=True)
    registry.save(target, {})
    registry.add(
        target,
        {
            "name": "PG Lib",
            "root": str(workspace / "pg-lib"),
            "docs": ["docs"],
            "vcs": {"enabled": False},
        },
    )
    registry.add(
        target,
        {
            "name": "PG Shop",
            "root": str(workspace / "pg-shop"),
            "docs": ["docs"],
            "linked": ["pg_lib"],
            "vcs": {"enabled": False},
        },
    )
    return ready


def test_u975_get_not_initialized_exposes_only_synthetic_contract(layout):
    _, main, target, _, client = layout
    body = client.get("/api/playground").json()
    assert body["state"] == "not_initialized"
    assert body["target"] == str(target)
    assert body["manifest"] is None and body["job"] is None
    assert body["ports"] == {"qdrant": 6434, "dashboard": 8788}
    assert body["actions_enabled"] is True
    assert [item["id"] for item in body["exercises"]] == [
        f"PG-{number:02d}" for number in range(1, 7)
    ]
    assert body["catalog_version"] == "0009.1"
    assert "sample_hashes" not in json.dumps(body)
    assert str(main) not in json.dumps(body["manifest"])


def test_u975_ready_manifest_and_projects_are_minimal(layout):
    manifest = ready_manifest(layout)
    body = layout[4].get("/api/playground").json()
    assert body["state"] == "ready"
    assert body["manifest"]["id"] == manifest.id
    assert body["manifest"]["generation"] == 1
    assert body["manifest"]["qdrant"] == {"url": manifest.qdrant_url, "port": 6434}
    assert {item["slug"] for item in body["projects"]} == {"pg_shop", "pg_lib"}
    assert body["projects"][0]["docs"] == ["docs"]
    assert all("vcs" not in item for item in body["projects"])
    assert "sample_hashes" not in body["manifest"]


def test_u976_commands_delegate_to_playground_internal_core():
    init = api_playground._command("init", {"confirm_model_download": True})
    reset = api_playground._command("reset", {"confirmed": True})
    remove = api_playground._command("remove", {"confirmed": True})
    assert init[:4] == [
        sys.executable,
        "-m",
        "limet2.playground",
        "--internal",
    ]
    assert init[4:] == ["init", "--confirm-model-download"]
    assert reset[4:] == ["reset"]
    assert remove[4:] == ["remove", "--yes"]


def test_u977_init_requires_separate_model_download_consent(layout):
    _, _, _, app, client = layout
    called = []
    app.state.playground_command = lambda action, body: (
        called.append((action, body))
        or [sys.executable, "-c", "print('ok')"]
    )
    app.state.playground_env = lambda: dict(os.environ)

    refused = client.post("/api/playground/init", json={"confirmed": True})
    assert refused.status_code == 409 and "download" in refused.json()["causa"].lower()
    assert called == []
    started = client.post(
        "/api/playground/init",
        json={"confirm_model_download": True},
    )
    assert started.status_code == 201
    assert called == [("init", {"confirm_model_download": True})]


@pytest.mark.parametrize("action", ["reset", "remove"])
def test_u977_destructive_actions_require_explicit_confirmation(layout, action):
    _, _, _, app, client = layout
    called = []
    app.state.playground_command = lambda name, body: called.append(name) or [
        sys.executable,
        "-c",
        "print('ok')",
    ]
    app.state.playground_env = lambda: dict(os.environ)
    refused = client.post(f"/api/playground/{action}", json={})
    assert refused.status_code == 409 and "Conferma" in refused.json()["errore"]
    assert called == []
    assert client.post(
        f"/api/playground/{action}",
        json={"confirmed": True},
    ).status_code == 201


def test_u977_playground_dashboard_cannot_delete_its_own_job_home(layout, monkeypatch):
    _, _, target, app, _ = layout
    app.state.home = target
    local = TestClient(
        app,
        base_url=f"http://127.0.0.1:{PORT}",
        headers=AUTH,
        raise_server_exceptions=False,
    )
    response = local.post(
        "/api/playground/remove",
        json={"confirmed": True},
    )
    assert response.status_code == 409
    assert "installazione principale" in response.json()["rimedio"]


def test_u978_playground_job_exposes_mutating_phase_and_survives_cancel_refusal(
    layout, tmp_path, monkeypatch
):
    _, _, _, app, client = layout
    home = app.state.home
    store = jobs.JobStore(home)
    app.state.job_store = store
    job = store.start("playground", "_playground", [
        sys.executable,
        "-c",
        "import time; time.sleep(60)",
    ])
    folder = store.root / job["id"]
    (folder / "progress.json").write_text(
        json.dumps({"phase": "mutating", "n": None, "total": None}),
        encoding="utf-8",
    )
    jobs.claim_playground_mutation({jobs.ENV_JOB_DIR: str(folder)})
    refused = client.post(f"/api/jobs/{job['id']}/cancel", json={})
    assert refused.status_code == 409
    assert store.get(job["id"])["stato"] == jobs.RUNNING
    jobs._terminate_tree(job["pid"])
    store.wait(job["id"], 5)
