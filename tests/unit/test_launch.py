"""T70 - `dashboard` command: start, reuse, stop (U609…U626, DB-01)."""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from limet2 import cli, jobs, launch, playground, qdrant
from limet2 import home as home_mod
from limet2.secrets import _acl_entries

PORT = 8791


class Sim:
    """Fake machine: processes, health answers, ports."""

    def __init__(self):
        self.live: set[int] = set()
        self.healthy: set[int] = set()
        self.next_pid = 4100
        self.spawned: list[tuple] = []
        self.terminated: list[int] = []
        self.verified_stops: list[dict] = []
        self.opened: list[str] = []
        self.qdrant_calls: list = []
        self.busy: set[int] = set()
        self.start_healthy = True
        self.start_alive = True
        self.qdrant_error: Exception | None = None
        self.browser_error: Exception | None = None
        self.stop_error: Exception | None = None
        self.now = 0.0

    def spawn(self, argv, env, log):
        pid = self.next_pid
        self.next_pid += 1
        self.spawned.append((list(argv), dict(env), log))
        if self.start_alive:
            self.live.add(pid)
        if self.start_healthy:
            self.healthy.add(self.port_of(argv))
        return pid

    @staticmethod
    def port_of(argv):
        return int(argv[argv.index("--port") + 1])

    def terminate(self, pid):
        self.terminated.append(pid)
        self.live.discard(pid)
        self.healthy.clear()

    def stop_verified(self, home, state):
        if self.stop_error:
            raise self.stop_error
        self.verified_stops.append(dict(state))
        self.terminate(int(state["pid"]))

    def ensure(self, home, values, **kw):
        self.qdrant_calls.append(dict(values))
        if self.qdrant_error:
            raise self.qdrant_error

    def browser(self, url):
        self.opened.append(url)
        if self.browser_error:
            raise self.browser_error

    def sleep(self, seconds):
        self.now += seconds

    def edges(self):
        return launch.Edges(
            spawn=self.spawn,
            probe=lambda port: {"ok": True, "versione": "0.2.0"} if port in self.healthy else None,
            alive=lambda pid: pid in self.live,
            process_started=lambda pid: 1_700_000_000.0 + pid,
            port_busy=lambda port: port in self.busy or port in self.healthy,
            terminate=self.terminate,
            stop_verified=self.stop_verified,
            ensure_qdrant=self.ensure,
            browser=self.browser,
            sleep=self.sleep,
            clock=lambda: self.now,
        )


def write_config(home: Path, *, port=PORT, browser=False, managed=False):
    home_mod.paths(home).config.write_text(
        f"general:\n  dashboard:\n    port: {port}\n    open_browser: {str(browser).lower()}\n"
        f"infra:\n  qdrant:\n    managed: {str(managed).lower()}\n",
        encoding="utf-8",
        newline="\n",
    )


@pytest.fixture
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home_mod.ensure_dirs(home_mod.paths(home))
    write_config(home)
    monkeypatch.setenv("LIMET2_HOME", str(home))
    sim = Sim()
    sim.home = home
    return sim


def run(env, *args, capsys):
    code = launch.main(list(args), edges=env.edges())
    out = capsys.readouterr()
    return code, out.out, out.err


def state(env):
    return json.loads(launch.state_path(env.home).read_text(encoding="utf-8"))


def test_u609_start_fresh(env, capsys, monkeypatch):
    reconciled = []
    monkeypatch.setattr(jobs.JobStore, "reconcile", lambda self: reconciled.append(1) or [])
    code, out, _ = run(env, capsys=capsys)
    assert code == 0
    [(argv, child_env, log)] = env.spawned
    assert argv[1:] == ["-m", "uvicorn", launch.APP, "--factory", "--host", "127.0.0.1", "--port", str(PORT)]
    saved = state(env)
    assert saved["port"] == PORT and saved["pid"] == 4100 and saved["avvio"]
    assert child_env[launch.ENV_TOKEN] == saved["token"] and child_env[launch.ENV_PORT] == str(PORT)
    assert child_env["LIMET2_HOME"] == str(env.home.resolve())
    assert saved["token"] not in " ".join(argv)
    assert f"http://127.0.0.1:{PORT}/#t={saved['token']}" in out
    assert log == home_mod.paths(env.home).logs / launch.LOG_NAME
    assert reconciled == [1]


def test_u610_second_call_reuses_same_instance(env, capsys):
    run(env, capsys=capsys)
    first = state(env)
    code, out, _ = run(env, capsys=capsys)
    assert code == 0 and len(env.spawned) == 1 and state(env) == first
    assert "già attiva" in out and first["token"] in out


def test_u611_dead_pid_replaced_with_new_token(env, capsys):
    run(env, capsys=capsys)
    old = state(env)
    env.live.clear()
    env.healthy.clear()
    code, _, _ = run(env, capsys=capsys)
    new = state(env)
    assert code == 0 and len(env.spawned) == 2
    assert new["token"] != old["token"] and new["pid"] != old["pid"]


def test_u612_live_pid_without_health_is_not_a_dashboard(env, capsys):
    run(env, capsys=capsys)
    env.healthy.clear()
    code, _, _ = run(env, capsys=capsys)
    assert code == 0 and len(env.spawned) == 2 and env.terminated == []


def test_u613_busy_port_is_an_error_without_fallback(env, capsys):
    env.busy.add(PORT)
    code, out, err = run(env, capsys=capsys)
    assert code == 1 and env.spawned == []
    assert "general.dashboard.port" in err and str(PORT) in err and "Causa" in err
    assert not launch.state_path(env.home).exists()


def test_u614_missing_venv_is_exit_2(env, tmp_path, capsys):
    assert "dashboard" in cli.VENV_COMMANDS
    assert cli.trampoline(["dashboard"], plugin_root=tmp_path / "plugin") == 2
    assert capsys.readouterr().err.strip()
    assert not launch.state_path(env.home).exists()


def test_u615_managed_qdrant_started_only_when_managed(env, capsys):
    write_config(env.home, managed=True)
    code, _, _ = run(env, capsys=capsys)
    assert code == 0 and len(env.qdrant_calls) == 1 and len(env.spawned) == 1
    assert env.qdrant_calls[0]["infra.qdrant.managed"] is True


def test_u616_unmanaged_qdrant_never_touched(env, capsys):
    run(env, capsys=capsys)
    assert env.qdrant_calls == []


def test_u617_qdrant_failure_is_a_warning(env, capsys):
    write_config(env.home, managed=True)
    env.qdrant_error = qdrant.QdrantError("binario mancante")
    code, out, err = run(env, capsys=capsys)
    assert code == 0 and "binario mancante" in err and "/#t=" in out and len(env.spawned) == 1


def test_u618_browser_follows_setting_and_url_always_printed(env, capsys):
    code, out, _ = run(env, capsys=capsys)
    assert env.opened == [] and "/#t=" in out
    env.live.clear(), env.healthy.clear()
    write_config(env.home, browser=True)
    code, out, _ = run(env, capsys=capsys)
    assert env.opened == [out.split("avviata: ")[1].strip()]
    env.live.clear(), env.healthy.clear()
    env.browser_error = RuntimeError("niente browser")
    assert run(env, capsys=capsys)[0] == 0


def test_u619_stop_running(env, capsys):
    run(env, capsys=capsys)
    pid = state(env)["pid"]
    code, out, _ = run(env, "--stop", capsys=capsys)
    assert code == 0 and env.terminated == [pid] and "fermata" in out
    assert env.verified_stops[0]["pid"] == pid
    assert env.verified_stops[0]["exe"] and env.verified_stops[0]["started"]
    assert not launch.state_path(env.home).exists()


def test_u620_stop_without_dashboard(env, capsys):
    code, out, _ = run(env, "--stop", capsys=capsys)
    assert code == 0 and "Nessuna dashboard attiva" in out and env.terminated == []


def test_u621_stop_with_dead_pid_cleans_up(env, capsys):
    run(env, capsys=capsys)
    env.live.clear()
    code, out, _ = run(env, "--stop", capsys=capsys)
    assert code == 0 and "Nessuna" in out and env.terminated == []
    assert not launch.state_path(env.home).exists()


def test_u622_stop_never_kills_an_unverified_pid(env, capsys):
    run(env, capsys=capsys)
    env.healthy.clear()
    code, out, _ = run(env, "--stop", capsys=capsys)
    assert code == 0 and env.terminated == [] and "conservato" in out
    assert launch.state_path(env.home).exists()


def test_u622b_stop_rejects_an_unverified_process_identity(env, capsys):
    run(env, capsys=capsys)
    saved = state(env)
    env.stop_error = playground.PlaygroundError("identità diversa")
    code, out, err = run(env, "--stop", capsys=capsys)
    assert code == 1 and env.terminated == [] and "Dashboard non fermata" in err
    assert state(env) == saved


def test_u622c_stop_keeps_state_until_the_port_is_released(env, capsys):
    run(env, capsys=capsys)
    env.busy.add(PORT)
    saved = state(env)
    code, out, _ = run(env, "--stop", capsys=capsys)
    assert code == 0 and env.terminated == [saved["pid"]]
    assert state(env) == saved and "conservato" in out


def test_u623_start_failures_leave_no_state(env, capsys):
    env.start_healthy = False
    code, _, err = run(env, capsys=capsys)
    assert code == 1 and env.terminated == [4100] and "dashboard.log" in err and "Rimedio" in err
    assert not launch.state_path(env.home).exists()
    env.start_alive = False
    env.now = 0.0
    launch.state_path(env.home).write_text('{"port": 1, "pid": 999999, "token": "vecchio"}', encoding="utf-8")
    code, _, _ = run(env, capsys=capsys)
    assert code == 1 and env.terminated == [4100] and not launch.state_path(env.home).exists()
    assert env.now == 0.0  # a process that died is reported at once, without waiting for the timeout


def test_u624_state_file_owner_only(env, capsys):
    run(env, capsys=capsys)
    path = launch.state_path(env.home)
    if os.name == "nt":
        assert _acl_entries(path)[0] == 1
    else:
        assert path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    "content",
    ["not json", "[]", '{"port": "8791", "pid": 1, "token": "t"}', '{"port": 8791, "pid": true, "token": "t"}', '{"port": 8791, "pid": 1, "token": ""}', '{"port": 8791, "pid": 1}'],
)
def test_u625_invalid_state_is_ignored(env, capsys, content):
    launch.state_path(env.home).write_text(content, encoding="utf-8")
    assert launch.read_state(env.home) is None
    code, _, _ = run(env, capsys=capsys)
    assert code == 0 and len(env.spawned) == 1 and launch.read_state(env.home)["pid"] == 4100


def test_u625b_unknown_option(env, capsys):
    code, _, err = run(env, "--forza", capsys=capsys)
    assert code == 2 and "--forza" in err and env.spawned == []


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(url, token=None):
    request = urllib.request.Request(url, headers={"X-Limet-Token": token} if token else {})
    try:
        with urllib.request.urlopen(request, timeout=5) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def test_u626_real_process_start_reuse_stop(env, capsys):
    port = free_port()
    write_config(env.home, port=port)
    try:
        assert launch.main([], environ=os.environ) == 0
        first = launch.read_state(env.home)
        assert first["port"] == port and launch.probe(port)["versione"]
        assert Path(first["cwd"]).resolve() == env.home.resolve()
        assert Path(first["exe"]).is_file() and first["started"]
        assert get(f"http://127.0.0.1:{port}/api/projects")[0] == 401
        assert get(f"http://127.0.0.1:{port}/api/projects", first["token"])[0] != 401
        assert launch.main([], environ=os.environ) == 0
        assert launch.read_state(env.home) == first
        assert launch.main(["--stop"]) == 0
        assert launch.probe(port) is None and not launch.state_path(env.home).exists()
    finally:
        state = launch.read_state(env.home)
        if state:
            jobs._terminate_tree(state["pid"])
    assert capsys.readouterr().out.count("http://127.0.0.1:") == 2
