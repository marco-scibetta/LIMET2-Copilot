"""T101 - doctor check, dashboard connection test and origin detection for VCS (U881…U896)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fixtures"))

import netguard  # noqa: E402
from fake_vcs import FakeVcs  # noqa: E402
from limet2 import doctor, registry  # noqa: E402
from limet2.dashboard import api_settings, doctor_it  # noqa: E402
from limet2.dashboard import app as app_mod  # noqa: E402
from test_cerebro_cli import Ambiente, amb  # noqa: E402,F401

TOKEN = "tok-" + "x" * 40
HEAD = {"X-Limet-Token": TOKEN}


def entry_for(fake, **over):
    vcs = {"enabled": True, "provider": fake.provider, "api_url": fake.url, "repo": "acme/widgets", "mode": "read"}
    vcs.update(over)
    return {"root": "x", "vcs": vcs}


def ctx(home):
    return doctor.Context(home, Path("."), Path("."), {})


@pytest.fixture(params=["github", "gitlab"])
def fake(request, monkeypatch):
    guard = netguard.install(monkeypatch)
    monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "tok-secret-123")
    monkeypatch.setenv("LIMET2_GITLAB_TOKEN", "tok-secret-123")
    with FakeVcs(request.param) as f:
        f.guard = guard
        yield f


def test_u881_disabled_gives_no_check_and_no_socket(tmp_path, monkeypatch):
    guard = netguard.install(monkeypatch)
    assert doctor.check_vcs(ctx(tmp_path), "p", {"root": "x"}) is None
    assert doctor.check_vcs(ctx(tmp_path), "p", {"vcs": {"enabled": False, "repo": "a/b"}}) is None
    assert doctor.check_vcs(ctx(tmp_path), "p", {"vcs": {"enabled": "true"}}) is None
    assert guard.sockets_opened == 0 and guard.attempts == []


def test_u882_enabled_and_reachable_is_ok_with_user_repo_mode(tmp_path, fake):
    c = doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake))
    assert c.status == doctor.OK and "acme/widgets" in c.cause and "bot" in c.cause and "mode read" in c.cause
    assert all(r.method == "GET" for r in fake.requests)


def test_u883_write_mode_with_a_read_only_token_warns(tmp_path, fake):
    fake.can_push = False
    c = doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake, mode="write"))
    assert c.status == doctor.WARN and "cannot push" in c.cause


def test_u884_read_mode_does_not_need_push(tmp_path, fake):
    fake.can_push = False
    assert doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake, mode="read")).status == doctor.OK


def test_u885_wrong_token_is_an_error_with_a_remedy_and_no_token_in_text(tmp_path, fake, monkeypatch):
    monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "bad-token-value")
    monkeypatch.setenv("LIMET2_GITLAB_TOKEN", "bad-token-value")
    c = doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake))
    assert c.status == doctor.ERROR and c.remedy and "bad-token-value" not in c.cause + c.remedy


def test_u886_missing_token_is_an_error_and_makes_no_request(tmp_path, fake, monkeypatch):
    monkeypatch.delenv("LIMET2_GITHUB_TOKEN")
    monkeypatch.delenv("LIMET2_GITLAB_TOKEN")
    c = doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake))
    assert c.status == doctor.ERROR and "token" in c.cause and fake.requests == []


def test_u887_login_variable_as_token_env_is_refused_before_any_request(tmp_path, fake):
    c = doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake, token_env="GITHUB_TOKEN"))
    assert c.status == doctor.ERROR and "GITHUB_TOKEN" in c.cause and fake.requests == []


def test_u888_unreachable_server_is_an_error_not_a_crash(tmp_path, fake):
    fake.inject(500, times=10)
    c = doctor.check_vcs(ctx(tmp_path), "p", entry_for(fake, timeout_seconds=2))
    assert c.status == doctor.ERROR and c.cause


def test_u889_italian_text_for_the_ok_and_warning_results():
    assert doctor_it.translate("connected to acme/w as bot (mode read)") == "collegato a acme/w come bot (modalità read)"
    assert doctor_it.translate("connected to acme/w, but the token cannot push") == "collegato a acme/w, ma il token non può scrivere"
    assert doctor_it.TITLES["Remote repository"] == "Repository remoto"


@pytest.fixture
def api(amb):  # noqa: F811
    root = amb.progetto("p")
    app = app_mod.create_app(amb.home, TOKEN, 8765, routers=[api_settings.router])
    client = TestClient(app, base_url="http://127.0.0.1:8765", raise_server_exceptions=False, headers=HEAD)
    client.amb, client.root = amb, root
    return client


def test_u890_dashboard_test_with_vcs_off_says_so_and_stays_offline(api, fake):
    registry.update(api.amb.home, "p", {"vcs": entry_for(fake, enabled=False)["vcs"]})
    r = api.post("/api/settings/repository/test?project=p").json()
    assert r["ok"] is False and r["disponibile"] is True and r["risultati"] == [] and "disattivata" in r["messaggio"]
    assert fake.requests == []


def test_u891_dashboard_test_with_vcs_on_reports_the_check(api, fake):
    registry.update(api.amb.home, "p", {"vcs": entry_for(fake)["vcs"]})
    r = api.post("/api/settings/repository/test?project=p").json()
    assert r["ok"] is True and r["risultati"][0]["id"] == "vcs" and r["risultati"][0]["stato"] == doctor.OK


def test_u892_dashboard_test_failure_is_not_ok(api, fake, monkeypatch):
    registry.update(api.amb.home, "p", {"vcs": entry_for(fake)["vcs"]})
    monkeypatch.setenv("LIMET2_GITHUB_TOKEN", "bad")
    monkeypatch.setenv("LIMET2_GITLAB_TOKEN", "bad")
    r = api.post("/api/settings/repository/test?project=p").json()
    assert r["ok"] is False and r["risultati"][0]["stato"] == doctor.ERROR


def test_u893_dashboard_test_needs_a_known_project(api):
    assert api.post("/api/settings/repository/test").status_code == 400
    assert api.post("/api/settings/repository/test?project=zz").status_code == 404


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def test_u894_detect_reads_the_local_origin_only(api, monkeypatch):
    guard = netguard.install(monkeypatch)
    git(api.root, "init", "-q")
    git(api.root, "remote", "add", "origin", "https://user:pw123@github.com/acme/widgets.git")
    r = api.get("/api/vcs/detect?project=p").json()
    assert r["suggerimento"]["provider"] == "github" and r["suggerimento"]["repo"] == "acme/widgets"
    assert r["salvato"] is False and "pw123" not in str(r)
    assert registry.load(api.amb.home)["p"].get("vcs") in (None, {}) and guard.refused == []


def test_u895_detect_without_a_remote_gives_an_empty_suggestion(api):
    git(api.root, "init", "-q")
    r = api.get("/api/vcs/detect?project=p").json()
    assert r["suggerimento"] == {} and r["origine"] == ""


def test_u896_detect_needs_a_known_project(api):
    assert api.get("/api/vcs/detect").status_code == 400
    assert api.get("/api/vcs/detect?project=zz").status_code == 404
