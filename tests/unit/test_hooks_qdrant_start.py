"""Qdrant start from sessionStart (T38: U306…U315, HK-09, Q-H1 = b)."""

import json
import os
import subprocess
import sys
import threading
import time

import pytest

from limet2 import config, hookio, qdrant, qdrant_ctl
from limet2 import home as home_mod
from limet2 import hooks as venv_hooks
from limet2.hooks import qdrant_start

BINARY = "qdrant.exe" if os.name == "nt" else "qdrant"


class FakeCtl:
    def __init__(self, fake, state=qdrant_ctl.FERMO, ready=False):
        self.fake = fake
        self.state = state
        self.ready = ready
        self.start_calls = 0
        self.delay = 0.0

    def status(self, qdir, url, managed=True):
        return qdrant_ctl.QdrantStatus(self.state, url, ready=self.ready)

    def start(self, qdir, binary, cfg, url, **kw):
        self.start_calls += 1
        time.sleep(self.delay)
        self.fake.ready = True
        self.state, self.ready = qdrant_ctl.ATTIVO, True
        return qdrant_ctl.QdrantStatus(qdrant_ctl.ATTIVO, url, pid=1, ready=True)


@pytest.fixture(autouse=True)
def clean_memory():
    qdrant.forget()
    yield
    qdrant.forget()


@pytest.fixture
def env(limet2_home_tmp, tmp_path, fake_qdrant):
    home = limet2_home_tmp
    fake_qdrant.ready = False
    config.write_defaults(home, qdrant_url=fake_qdrant.url)
    lock = tmp_path / "qdrant.lock"
    lock.write_text(json.dumps({"version": "9.9.9", "assets": {}}), encoding="utf-8")
    binary = home_mod.paths(home).qdrant_version_dir("9.9.9") / BINARY
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"")
    ctl = FakeCtl(fake_qdrant)

    def ensure(h, values):
        qdrant.ensure_running(h, values, lock_path=lock, ctl=ctl, wait=0.3)

    return type("Env", (), {"home": home, "fake": fake_qdrant, "ctl": ctl, "ensure": staticmethod(ensure)})


def write_config(home, **changes):
    values = dict(config.load(home).values)
    values.update(changes)
    config.save(home, values)


def hook_input():
    return hookio.parse(json.dumps({"cwd": "."}).encode(), "sessionStart")


@pytest.fixture
def spawned(monkeypatch):
    calls = []
    monkeypatch.setattr(qdrant_start, "spawn", lambda home: calls.append(home))
    return calls


def test_starts_with_managed_yes(env):  # U306
    assert qdrant_start.run(env.home, env.ensure) == "ok"
    assert env.ctl.start_calls == 1
    assert qdrant.ready(env.fake.url)
    assert "ok" in (env.home / "logs" / qdrant_start.LOG_NAME).read_text(encoding="utf-8")


def test_managed_no_does_not_start(env, spawned):  # U307
    write_config(env.home, **{"infra.qdrant.managed": False})
    assert qdrant_start.on_session_start(hook_input(), env.home) is None
    assert spawned == []
    assert qdrant_start.run(env.home, env.ensure) == "skipped"
    assert env.ctl.start_calls == 0


@pytest.mark.parametrize("url", ["http://qdrant.example.com:6333", "https://10.0.0.5:6333"])
def test_external_url_does_not_start(env, spawned, url):  # U308
    write_config(env.home, **{"infra.qdrant.url": url})
    qdrant_start.on_session_start(hook_input(), env.home)
    assert spawned == []
    assert qdrant_start.run(env.home, env.ensure) == "skipped"


@pytest.mark.parametrize("autostart", [True, False])
def test_autostart_ignored(env, spawned, autostart):  # U309
    write_config(env.home, **{"infra.qdrant.autostart": autostart})
    qdrant_start.on_session_start(hook_input(), env.home)
    assert spawned == [env.home]
    assert qdrant_start.run(env.home, env.ensure) == "ok"


def test_foreign_process_on_port(env):  # U310
    env.ctl.state = qdrant_ctl.ESTRANEO
    assert qdrant_start.run(env.home, env.ensure) == "error"
    assert env.ctl.start_calls == 0
    detail = (env.home / "logs" / qdrant_start.LOG_NAME).read_text(encoding="utf-8")
    assert "error" in detail and "QdrantError" in detail


def test_hook_does_not_wait(env, monkeypatch):  # U311
    children = []
    real_popen = subprocess.Popen

    def slow_child(cmd, **kw):
        child = real_popen([sys.executable, "-c", "import time; time.sleep(5)"], **kw)
        children.append(child)
        return child

    monkeypatch.setattr(qdrant_start, "spawn", _REAL_SPAWN)
    monkeypatch.setattr(subprocess, "Popen", slow_child)
    started = time.monotonic()
    try:
        out = qdrant_start.on_session_start(hook_input(), env.home)
        assert time.monotonic() - started < 1.0
        assert out is None
        assert children and children[0].poll() is None
    finally:
        for child in children:
            child.kill()
            child.wait()


def test_detached_flags_windows():  # U312
    flags = qdrant_start.detach_kwargs(True)["creationflags"]
    assert flags & 0x8 and flags & 0x200
    assert "start_new_session" not in qdrant_start.detach_kwargs(True)


def test_detached_flags_posix():  # U313
    assert qdrant_start.detach_kwargs(False) == {"start_new_session": True}


def test_real_spawn_passes_detach_options(env, monkeypatch):
    seen = {}

    def fake_popen(cmd, **kw):
        seen.update(kw, cmd=cmd)
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    _REAL_SPAWN(env.home)
    assert seen["cmd"][1:] == ["-m", "limet2.hooks.qdrant_start"]
    assert seen["env"]["LIMET2_HOME"] == str(env.home)
    assert str(qdrant_start._lib_dir()) in seen["env"]["PYTHONPATH"]
    assert seen["stdin"] == subprocess.DEVNULL and seen["stdout"] == subprocess.DEVNULL
    expected = qdrant_start.detach_kwargs(os.name == "nt")
    assert all(seen[k] == v for k, v in expected.items())


def test_two_sessions_one_start(env):  # U314
    env.ctl.delay = 0.3
    results = []
    threads = [threading.Thread(target=lambda: results.append(qdrant_start.run(env.home, env.ensure))) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == ["ok", "ok"]
    assert env.ctl.start_calls == 1


def test_already_running_no_action(env):  # U315
    env.fake.ready = True
    env.ctl.state, env.ctl.ready = qdrant_ctl.ATTIVO, True
    assert qdrant_start.run(env.home, env.ensure) == "ok"
    assert env.ctl.start_calls == 0


def test_run_never_raises_on_broken_config(env):
    (env.home / "config.yaml").write_text("infra: [unclosed", encoding="utf-8")
    assert qdrant_start.run(env.home, env.ensure) == "error"


def test_session_start_chain_spawns_and_adds_no_context(env, spawned):
    out = venv_hooks.dispatch("sessionStart", json.dumps({"cwd": str(env.home)}).encode(), env.home)
    assert spawned == [env.home]
    assert out is None or "Qdrant" not in out.get("additionalContext", "")


def test_spawn_failure_does_not_break_hook(env, monkeypatch):
    def boom(home):
        raise OSError("no process")

    monkeypatch.setattr(qdrant_start, "spawn", boom)
    assert qdrant_start.on_session_start(hook_input(), env.home) is None
    assert "error" in (env.home / "logs" / "hooks.log").read_text(encoding="utf-8")


_REAL_SPAWN = qdrant_start.__dict__["spawn"]
