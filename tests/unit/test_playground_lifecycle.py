"""Lifecycle and isolation tests for the playground (0009, U952-U986)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from limet2 import config, ingest, launch, playground as pg, qdrant, qdrant_ctl, registry
from limet2.dashboard import api_jobs, api_projects, api_system, app as app_mod
from limet2 import home as home_mod

REAL_PORT_PROBE = pg._port_is_listening


@pytest.fixture
def layout(tmp_path: Path):
    user = tmp_path / "utente"
    main = user / ".limet2-copilot"
    plugin = tmp_path / "plugin"
    samples = plugin / "playground"
    (main).mkdir(parents=True)
    (samples / "pg-shop").mkdir(parents=True)
    (samples / "pg-lib").mkdir(parents=True)
    (samples / "pg-shop" / "docs").mkdir()
    (samples / "pg-lib" / "docs").mkdir()
    (samples / "pg-shop" / "README.md").write_text("# Shop\n", encoding="utf-8")
    (samples / "pg-lib" / "README.md").write_text("# Library\n", encoding="utf-8")
    (samples / "pg-shop" / "docs" / "overview.md").write_text("# Shop docs\n", encoding="utf-8")
    (samples / "pg-lib" / "docs" / "overview.md").write_text("# Library docs\n", encoding="utf-8")
    (plugin / "plugin.json").write_text('{"version":"0.3.0"}\n', encoding="utf-8")
    return user, main, plugin, samples


@pytest.fixture(autouse=True)
def no_external_playground_listeners(monkeypatch):
    monkeypatch.setattr(pg, "_port_is_listening", lambda port: False)


def runner(calls, code=0):
    def run(command, env, cwd, home):
        calls.append((list(command), dict(env), Path(cwd), Path(home)))
        return pg.SetupRun(code)

    return run


def initialize(layout, *, code=0, setup_runner=None, confirm=False):
    user, main, plugin, samples = layout
    calls = []
    run = setup_runner or runner(calls, code)
    manifest = pg.init_playground(
        main,
        plugin,
        samples,
        target=pg.default_home(user),
        confirm_model_download=confirm,
        environ={
            "PATH": os.environ.get("PATH", ""),
            "LIMET2_HOME": str(main),
            "LIMET2_INFRA__QDRANT__URL": "http://127.0.0.1:6333",
            "LIMET2_INFRA__QDRANT__MANAGED": "false",
            pg.SESSION_ENV: "999",
            pg.SESSION_ID_ENV: "old-id",
        },
        setup_runner=run,
    )
    return manifest, calls


def session(manifest):
    return {
        pg.SESSION_ENV: str(manifest.generation),
        pg.SESSION_ID_ENV: manifest.id,
    }


def test_packaged_sample_roots_exist_for_default_init():
    sample_root = pg.default_sample_root(home_mod.PLUGIN_DIR)
    hashes = pg._sample_hashes(sample_root)
    assert set(hashes) == set(pg.SAMPLE_NAMES)


def test_init_isolated_config_registry_wrappers_and_idempotence(layout):
    user, main, _, _ = layout
    manifest, calls = initialize(layout, confirm=True)
    home = manifest.home
    assert manifest.state == "ready" and manifest.generation == 1
    assert len(calls) == 1
    command, env, cwd, target = calls[0]
    assert command[-2:] == ["--qdrant-port", "6434"] or command[-3:] == ["--qdrant-port", "6434", "--confirm-model-download"]
    assert "--confirm-model-download" in command
    assert env["LIMET2_HOME"] == str(home)
    assert "LIMET2_INFRA__QDRANT__URL" not in env
    assert "LIMET2_INFRA__QDRANT__MANAGED" not in env
    assert pg.SESSION_ENV not in env
    assert pg.SESSION_ID_ENV not in env
    assert cwd == target == home
    values = config.file_values(home)
    assert values["general.playground"] is True
    assert values["general.dashboard.port"] == 8788
    assert values["infra.qdrant.managed"] is True
    assert values["infra.qdrant.port"] == 6434
    assert values["infra.qdrant.url"] == "http://127.0.0.1:6434"
    native = (home / "qdrant" / "config.yaml").read_text(encoding="utf-8")
    assert "http_port: 6434" in native
    assert json.dumps(str(home / "qdrant" / "storage")) in native
    assert json.dumps(str(home / "qdrant" / "snapshots")) in native
    projects = registry.load(home)
    assert set(projects) == {"pg_lib", "pg_shop"}
    assert all(Path(entry["root"]).parent == home / "workspace" for entry in projects.values())
    assert all(entry["docs"] == ["docs"] and entry["vcs"]["enabled"] is False for entry in projects.values())
    assert projects["pg_shop"]["linked"] == ["pg_lib"]
    assert (home / "start-playground.ps1").is_file()
    assert (home / "start-playground.sh").is_file()
    assert config.list_backups(home) == []

    calls.clear()
    again = pg.init_playground(
        main,
        layout[2],
        layout[3],
        target=pg.default_home(user),
        setup_runner=runner(calls),
    )
    assert again == manifest and calls == []


def test_init_failure_leaves_initializing_and_retry_succeeds(layout):
    user, main, plugin, samples = layout
    first = []
    with pytest.raises(pg.PlaygroundError, match="codice 1"):
        pg.init_playground(
            main,
            plugin,
            samples,
            target=pg.default_home(user),
            setup_runner=runner(first, 1),
        )
    target = pg.default_home(user)
    failed = pg.load_manifest(target, main)
    assert failed.state == "initializing" and failed.phase == "setup"
    assert not pg._runtime_setup_path(target).exists()

    second = []
    ready = pg.init_playground(
        main,
        plugin,
        samples,
        target=target,
        setup_runner=runner(second, 0),
    )
    assert ready.state == "ready" and len(second) == 1


def test_init_rejects_unowned_nonempty_target(layout):
    user, main, plugin, samples = layout
    target = pg.default_home(user)
    target.mkdir()
    (target / "keep.txt").write_text("protected", encoding="utf-8")
    with pytest.raises(pg.PlaygroundError, match="non è stato cancellato nulla"):
        pg.init_playground(main, plugin, samples, target=target, setup_runner=runner([]))
    assert (target / "keep.txt").read_text(encoding="utf-8") == "protected"


def test_reset_restores_canonical_baseline_twice(layout):
    manifest, _ = initialize(layout)
    home = manifest.home
    values = config.file_values(home)
    values["general.display_name"] = "modificato"
    config.save(home, values)
    (home / "secrets.yaml").write_text("x", encoding="utf-8")
    (home / "cache" / "extra").mkdir(parents=True)
    (home / "cache" / "extra" / "a.txt").write_text("a", encoding="utf-8")
    (home / "workspace" / "pg-shop" / "extra.txt").write_text("x", encoding="utf-8")
    (home / "projects.json").write_text("{}", encoding="utf-8")

    reset = pg.reset_playground(layout[1], layout[3], target=home)
    assert reset.state == "ready" and reset.generation == 2 and reset.last_reset_at
    assert config.file_values(home)["general.display_name"] != "modificato"
    assert not (home / "secrets.yaml").exists()
    assert not (home / "cache").exists()
    assert not (home / "workspace" / "pg-shop" / "extra.txt").exists()
    assert set(registry.load(home)) == {"pg_lib", "pg_shop"}
    assert config.list_backups(home) == []
    assert not pg.paths(home).reset_marker.exists()
    assert f"L2C_PG_GENERATION = '{reset.generation}'" in (home / "start-playground.ps1").read_text(encoding="utf-8")
    assert f"L2C_PG_ID = '{reset.id}'" in (home / "start-playground.ps1").read_text(encoding="utf-8")

    again = pg.reset_playground(layout[1], layout[3], target=home)
    assert again.generation == 3
    assert not pg.paths(home).reset_marker.exists()


def test_reset_recovers_after_quarantine_failure(layout, monkeypatch):
    manifest, _ = initialize(layout)
    original = pg._delete_reset_quarantines
    monkeypatch.setattr(
        pg,
        "_delete_reset_quarantines",
        lambda marker: (_ for _ in ()).throw(RuntimeError("fault")),
    )
    with pytest.raises(RuntimeError, match="fault"):
        pg.reset_playground(layout[1], layout[3], target=manifest.home)
    current = pg.load_manifest(manifest.home, layout[1])
    reset_marker = pg.load_reset_marker(manifest.home, current)
    assert current.state == "resetting" and reset_marker and reset_marker.phase == "deleting"

    monkeypatch.setattr(pg, "_delete_reset_quarantines", original)
    recovered = pg.reset_playground(layout[1], layout[3], target=manifest.home)
    assert recovered.state == "ready" and recovered.generation == 2
    assert not pg.paths(manifest.home).reset_marker.exists()


def test_reset_rejects_nested_mount_before_stopping_services(layout, monkeypatch):
    manifest, _ = initialize(layout)
    mounted = manifest.home / "workspace" / "pg-shop" / "mounted"
    mounted.mkdir()
    stopped = []
    monkeypatch.setattr(pg, "stop_playground_services", lambda *args: stopped.append(True))
    real_crosses = pg._crosses_mount
    monkeypatch.setattr(
        pg,
        "_crosses_mount",
        lambda base, candidate: True
        if Path(candidate).resolve() == mounted.resolve()
        else real_crosses(base, candidate),
    )
    with pytest.raises(pg.PlaygroundError, match="mount"):
        pg.reset_playground(layout[1], layout[3], target=manifest.home)
    assert stopped == []
    current = pg.load_manifest(manifest.home, layout[1])
    assert current.state == "resetting"


def test_remove_without_and_with_confirmation(layout):
    manifest, _ = initialize(layout)
    with pytest.raises(pg.PlaygroundError, match="non confermata"):
        pg.remove_playground(manifest.home)
    assert pg.remove_playground(manifest.home, confirmed=True) is True
    assert not manifest.home.exists()
    assert not pg.paths(manifest.home).remove_marker.exists()
    assert not pg.paths(manifest.home).lock.exists()


def test_remove_recovers_after_tombstone_delete_failure(layout, monkeypatch):
    manifest, _ = initialize(layout)
    original = pg.shutil.rmtree
    failed = False

    def rmtree(path, *args, **kwargs):
        nonlocal failed
        candidate = Path(path)
        if candidate.name.startswith(f"{manifest.home.name}.removing-") and not failed:
            failed = True
            raise OSError("fault")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(pg.shutil, "rmtree", rmtree)
    with pytest.raises(OSError, match="fault"):
        pg.remove_playground(manifest.home, confirmed=True)
    marker = pg.load_remove_marker(manifest.home)
    assert marker and marker.phase == "deleting"
    assert not manifest.home.exists() and marker.tombstone.exists()

    monkeypatch.setattr(pg.shutil, "rmtree", original)
    assert pg.remove_playground(manifest.home, confirmed=True) is True
    assert not marker.tombstone.exists()
    assert not pg.paths(manifest.home).remove_marker.exists()


def test_remove_recovers_prepared_marker_after_rename(layout):
    manifest, _ = initialize(layout)
    marker = pg.new_remove_marker(
        pg.transition_manifest(manifest, "removing", "prepared")
    )
    pg.save_remove_marker(manifest.home, marker)
    manifest.home.rename(marker.tombstone)
    assert pg.remove_playground(manifest.home, confirmed=True) is True
    assert not marker.tombstone.exists()
    assert not pg.paths(manifest.home).remove_marker.exists()


def test_stop_record_uses_only_the_acquired_lease(layout, monkeypatch):
    manifest, _ = initialize(layout)
    exe = manifest.home / "qdrant" / "1.20.4" / ("qdrant.exe" if os.name == "nt" else "qdrant")
    exe.parent.mkdir(parents=True)
    exe.write_text("fake", encoding="utf-8")
    manifest.qdrant_pid.parent.mkdir(parents=True, exist_ok=True)
    manifest.qdrant_pid.write_text(
        json.dumps(
            {
                "pid": 1234,
                "exe": str(exe),
                "started": "2026-12-20T09:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    calls = []

    class Lease:
        pid = 1234

        def __enter__(self):
            return self

        def __exit__(self, *args):
            calls.append("closed")

        def terminate(self, sig):
            calls.append(("terminate", sig))

        def wait(self, timeout):
            calls.append(("wait", timeout))
            return True

    monkeypatch.setattr(pg, "process_alive_known", lambda pid: True)
    monkeypatch.setattr(pg, "acquire_process_lease", lambda *args, **kwargs: Lease())
    invalidated = []
    monkeypatch.setattr(qdrant, "invalidate", invalidated.append)
    assert pg.stop_playground_services(manifest.home, manifest)
    assert calls == [("terminate", 15), ("wait", 15.0), "closed"]
    assert invalidated == [manifest.qdrant_url]
    assert not manifest.qdrant_pid.exists()


def test_stop_playground_qdrant_rejects_reused_pid(layout, monkeypatch):
    manifest, _ = initialize(layout)
    exe = (
        manifest.home
        / "qdrant"
        / "1.20.4"
        / ("qdrant.exe" if os.name == "nt" else "qdrant")
    )
    exe.parent.mkdir(parents=True)
    exe.write_text("fake", encoding="utf-8")
    started = "2026-12-20T09:00:00+00:00"
    manifest.qdrant_pid.write_text(
        json.dumps(
            {
                "pid": 1234,
                "exe": str(exe),
                "started": started,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(pg, "process_alive_known", lambda pid: True)
    real_acquire = pg.acquire_process_lease

    def reused_lease(record, home, allowed_root):
        return real_acquire(
            record,
            home,
            allowed_root,
            process_exe=lambda pid: str(exe),
            process_start=lambda pid: datetime.fromisoformat(started).timestamp() + 30,
            process_working_dir=lambda pid: manifest.home / "qdrant",
        )

    monkeypatch.setattr(pg, "acquire_process_lease", reused_lease)
    invalidated = []
    monkeypatch.setattr(qdrant, "invalidate", invalidated.append)
    with pytest.raises(pg.PlaygroundError, match="istante di avvio diverso"):
        pg.stop_playground_qdrant(manifest.home, manifest)
    assert manifest.qdrant_pid.exists()
    assert invalidated == []


def test_service_gate_uses_manifest_generation(layout):
    manifest, _ = initialize(layout)
    with pytest.raises(pg.PlaygroundError, match="sessione playground"):
        pg.require_service_session(manifest.home, {})
    pg.require_service_session(
        manifest.home,
        session(manifest),
    )
    resetting = pg.transition_manifest(manifest, "resetting", "quarantine")
    pg.save_manifest(manifest.home, resetting, resetting.main_home)
    with pytest.raises(pg.PlaygroundError, match="resetting"):
        pg.require_service_session(
            manifest.home,
            session(resetting),
        )


def test_service_gate_rejects_an_incarnation_reused_by_reinit(layout):
    manifest, _ = initialize(layout)
    stale = session(manifest)
    assert pg.remove_playground(manifest.home, confirmed=True) is True
    with pytest.raises(pg.PlaygroundError, match="obsoleta"):
        pg.require_service_session(manifest.home, stale)
    recreated, _ = initialize(layout)
    assert recreated.generation == 1
    assert recreated.id != manifest.id
    with pytest.raises(pg.PlaygroundError, match="non autorizzata"):
        pg.require_service_session(recreated.home, stale)
    pg.require_service_session(recreated.home, session(recreated))


def test_service_guard_reenters_for_nested_qdrant_start(layout):
    manifest, _ = initialize(layout)
    allowed = session(manifest)
    with pg.service_guard(manifest.home, allowed, timeout=0.2):
        with pg.service_guard(manifest.home, allowed, timeout=0.2):
            pass
    assert not pg.paths(manifest.home).lock.exists()


@pytest.mark.parametrize("operation", ["reset", "remove"])
def test_busy_listener_prevents_reset_or_remove_deletion(layout, monkeypatch, operation):
    manifest, _ = initialize(layout)
    sample = manifest.home / "workspace" / "pg-shop" / "README.md"
    original = sample.read_text(encoding="utf-8")
    monkeypatch.setattr(pg, "_port_is_listening", lambda port: port == pg.QDRANT_PORT)
    if operation == "reset":
        with pytest.raises(pg.PlaygroundError, match=str(pg.QDRANT_PORT)):
            pg.reset_playground(layout[1], layout[3], target=manifest.home)
    else:
        with pytest.raises(pg.PlaygroundError, match=str(pg.QDRANT_PORT)):
            pg.remove_playground(manifest.home, confirmed=True)
    assert sample.read_text(encoding="utf-8") == original
    assert manifest.home.is_dir()


@pytest.mark.parametrize("operation", ["reset", "remove"])
def test_paused_ingest_prevents_lifecycle_mutation(layout, monkeypatch, operation):
    manifest, _ = initialize(layout)
    for key, value in session(manifest).items():
        monkeypatch.setenv(key, value)

    monkeypatch.setattr(qdrant, "_owned_playground_qdrant", lambda *args, **kwargs: None)
    entered = threading.Event()
    release = threading.Event()
    errors = []

    def paused_scan(project):
        entered.set()
        if not release.wait(10):
            raise AssertionError("test non ha rilasciato ingest")
        return [], []

    class Client:
        def ensure_collection(self, *args):
            pass

        def ensure_keyword_index(self, *args):
            pass

    monkeypatch.setattr(ingest, "_scan", paused_scan)
    monkeypatch.setattr(ingest, "_check_collection", lambda *args: False)
    real_acquire = pg.acquire_lock

    def fast_lock(home, **kwargs):
        kwargs.setdefault("timeout", 0.1)
        return real_acquire(home, **kwargs)

    monkeypatch.setattr(pg, "acquire_lock", fast_lock)

    def run_ingest():
        try:
            ingest.ingest(
                manifest.home,
                config.file_values(manifest.home),
                {
                    "name": "PG Shop",
                    "root": str(manifest.home / "workspace" / "pg-shop"),
                    "docs": ["README.md"],
                },
                client=Client(),
                embedder=object(),
            )
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=run_ingest)
    worker.start()
    assert entered.wait(5), errors
    sample = manifest.home / "workspace" / "pg-shop" / "README.md"
    before = sample.read_text(encoding="utf-8")
    with pytest.raises(pg.PlaygroundError, match="operazione playground già in corso"):
        if operation == "reset":
            pg.reset_playground(layout[1], layout[3], target=manifest.home)
        else:
            pg.remove_playground(manifest.home, confirmed=True)
    assert sample.read_text(encoding="utf-8") == before
    assert pg.load_manifest(manifest.home, layout[1]).state == "ready"
    release.set()
    worker.join(10)
    assert not worker.is_alive() and errors == []
    assert (manifest.home / "cache" / "manifests" / "pg_shop.json").is_file()


def test_port_listener_is_checked_without_socket_probe(monkeypatch):
    calls = []
    monkeypatch.setattr(
        pg,
        "_port_is_listening",
        lambda port: calls.append(port) or port == 8788,
    )
    with pytest.raises(pg.PlaygroundError, match="8788"):
        pg.require_ports_unbound(6434, 8788)
    assert calls == [6434, 8788]


@pytest.mark.skipif(os.name != "nt", reason="netstat Windows")
def test_windows_netstat_parses_listener_before_pid(monkeypatch):
    result = subprocess.CompletedProcess(
        ["netstat"],
        0,
        stdout=(
            "  Proto  Local Address          Foreign Address        State           PID\n"
            "  TCP    0.0.0.0:6434           0.0.0.0:0              LISTENING       1234\n"
        ),
        stderr="",
    )
    monkeypatch.setattr(pg.subprocess, "run", lambda *args, **kwargs: result)
    assert REAL_PORT_PROBE(6434) is True


@pytest.mark.skipif(os.name == "nt", reason="bash wrapper")
def test_bash_launcher_clears_limet_overrides(layout, tmp_path):
    manifest, _ = initialize(layout)
    fake = tmp_path / "bin"
    fake.mkdir()
    capture = tmp_path / "capture.txt"
    copilot = fake / "copilot"
    copilot.write_text(
        "#!/usr/bin/env bash\nprintf '%s\\n' \"$LIMET2_HOME\" \"$L2C_PG_GENERATION\" \"$L2C_PG_ID\" \"${LIMET2_POISON-}\" \"${L2C_PG_OLD-}\" \"$@\" > \"$CAPTURE_FILE\"\n",
        encoding="utf-8",
    )
    copilot.chmod(0o700)
    env = dict(
        os.environ,
        PATH=str(fake) + os.pathsep + os.environ.get("PATH", ""),
        LIMET2_POISON="danger",
        L2C_PG_ID="poison-id",
        L2C_PG_OLD="danger",
        CAPTURE_FILE=str(capture),
    )
    subprocess.run(["bash", str(manifest.home / "start-playground.sh")], env=env, check=True)
    lines = capture.read_text(encoding="utf-8-sig").splitlines()
    assert lines[:4] == [str(manifest.home), str(manifest.generation), manifest.id, ""]
    assert lines[4] == ""
    assert lines[5:] == ["-C", str(manifest.home / "workspace" / "pg-shop")]


@pytest.mark.skipif(os.name != "nt", reason="PowerShell wrapper")
def test_powershell_launcher_clears_limet_overrides(layout, tmp_path):
    manifest, _ = initialize(layout)
    capture = tmp_path / "capture.txt"
    env = dict(
        os.environ,
        LIMET2_POISON="danger",
        L2C_PG_ID="poison-id",
        L2C_PG_OLD="danger",
        CAPTURE_FILE=str(capture),
    )
    script = manifest.home / "start-playground.ps1"
    command = (
        "function global:copilot { "
        "$poison = if ($env:LIMET2_POISON) { $env:LIMET2_POISON } else { '' }; "
        "$old = if ($env:L2C_PG_OLD) { $env:L2C_PG_OLD } else { '' }; "
        "(@($env:LIMET2_HOME, $env:L2C_PG_GENERATION, $env:L2C_PG_ID, $poison, $old) + $args) | "
        "Set-Content -LiteralPath $env:CAPTURE_FILE -Encoding UTF8 }; "
        f"& '{str(script).replace(chr(39), chr(39) * 2)}'"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        env=env,
        check=True,
    )
    lines = capture.read_text(encoding="utf-8-sig").splitlines()
    assert lines[:5] == [str(manifest.home), str(manifest.generation), manifest.id, "", ""]
    assert lines[5:] == ["-C", str(manifest.home / "workspace" / "pg-shop")]


@pytest.mark.skipif(sys.platform == "darwin", reason="macOS non supportato da DC-31")
def test_process_lease_terminates_the_validated_process(layout, tmp_path):
    manifest, _ = initialize(layout)
    proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        cwd=manifest.home,
    )
    try:
        started = pg.process_started(proc.pid)
        assert started is not None
        record = {
            "pid": proc.pid,
            "exe": pg.qdrant_ctl._process_exe(proc.pid),
            "home": str(manifest.home),
            "started": datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds"),
            "cwd": str(manifest.home),
        }
        assert record["exe"]
        with pg.acquire_process_lease(record, manifest.home, Path(record["exe"])) as lease:
            assert lease.pid == proc.pid
            lease.terminate()
            assert lease.wait(10)
        assert proc.wait(timeout=10) != 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def test_process_lease_rejects_pid_reuse_before_open(layout):
    manifest, _ = initialize(layout)
    exe = Path(sys.executable).resolve()
    started = "2026-12-20T09:00:00+00:00"
    record = {
        "pid": 4321,
        "exe": str(exe),
        "home": str(manifest.home),
        "started": started,
        "cwd": str(manifest.home),
    }
    with pytest.raises(pg.PlaygroundError):
        pg.acquire_process_lease(
            record,
            manifest.home,
            exe,
            process_exe=lambda pid: str(exe),
            process_start=lambda pid: datetime.fromisoformat(started).timestamp() + 30,
            process_working_dir=lambda pid: manifest.home,
        )


def test_setup_lock_blocks_lifecycle_when_parent_record_is_missing(layout):
    manifest, _ = initialize(layout)
    proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        cwd=manifest.home,
    )
    try:
        started = pg.process_started(proc.pid)
        assert started is not None
        (manifest.home / "setup.lock").write_text(
            json.dumps(
                {
                    "pid": proc.pid,
                    "started": datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds"),
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(pg.PlaygroundError, match="setup.lock"):
            pg._check_setup_record(manifest.home)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(10)


def test_setup_spawning_sentinel_fails_closed_after_parent_crash(layout, monkeypatch):
    manifest, _ = initialize(layout)
    pg._write_setup_spawning_record(manifest.home)
    monkeypatch.setattr(pg, "process_alive_known", lambda pid: False)
    with pytest.raises(pg.PlaygroundError, match="senza identità"):
        pg._check_setup_record(manifest.home)
    assert pg._runtime_setup_path(manifest.home).exists()


def test_setup_spawn_failure_removes_only_its_sentinel(layout, monkeypatch):
    manifest, _ = initialize(layout)
    monkeypatch.setattr(
        pg.subprocess,
        "Popen",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("spawn failed")),
    )
    with pytest.raises(OSError, match="spawn failed"):
        pg._run_setup_child(["setup"], {}, manifest.home, manifest.home)
    assert not pg._runtime_setup_path(manifest.home).exists()


def test_qdrant_and_dashboard_service_gate(layout, monkeypatch):
    manifest, _ = initialize(layout)
    values = config.file_values(manifest.home)
    with pytest.raises(qdrant.QdrantError, match="sessione playground"):
        qdrant.ensure_running(manifest.home, values, ctl=object(), lock_path=Path(__file__))
    with pytest.raises(launch.LaunchError, match="sessione playground"):
        launch.start(manifest.home, {})
    allowed = session(manifest)
    pg.require_service_session(manifest.home, allowed)


def test_redirected_playground_qdrant_config_is_refused_before_contact(layout, monkeypatch):
    manifest, _ = initialize(layout)
    allowed = session(manifest)
    for key, value in allowed.items():
        monkeypatch.setenv(key, value)
    values = config.file_values(manifest.home)
    redirected = {**values, "infra.qdrant.url": "http://127.0.0.1:6433"}
    contacted = []

    class NoContact:
        def status(self, *args, **kwargs):
            contacted.append(True)
            raise AssertionError("Qdrant contattato prima della validazione")

    qdrant.forget()
    with pytest.raises(qdrant.QdrantError, match="configurazione playground protetta"):
        qdrant.ensure_running(manifest.home, redirected, ctl=NoContact())
    assert contacted == []
    with pytest.raises(config.ConfigError, match="protetta"):
        config.save(manifest.home, redirected)
    assert config.file_values(manifest.home)["infra.qdrant.url"] == manifest.qdrant_url
    monkeypatch.setenv(
        config.env_name("infra.qdrant.url"),
        "http://127.0.0.1:6433",
    )
    with pytest.raises(config.ConfigError, match="protetta"):
        config.load(manifest.home)
    with pytest.raises(ingest.IngestError, match="protetta"):
        ingest.ingest(manifest.home, redirected, "missing-project")
    monkeypatch.delenv(config.env_name("infra.qdrant.url"))
    with pytest.raises(pg.PlaygroundError, match="protetta"):
        api_projects.effective_infra(
            manifest.home,
            {"infra": {"qdrant": {"url": "http://127.0.0.1:6433"}}},
        )


def test_ingest_refuses_playground_without_the_launcher_session(layout):
    manifest, _ = initialize(layout)
    with pytest.raises(ingest.IngestError, match="sessione playground"):
        ingest.ingest(
            manifest.home,
            config.file_values(manifest.home),
            "missing-project",
        )


def test_altered_native_qdrant_config_is_refused_before_contact(layout, monkeypatch):
    manifest, _ = initialize(layout)
    for key, value in session(manifest).items():
        monkeypatch.setenv(key, value)
    values = config.file_values(manifest.home)
    native = manifest.home / "qdrant" / "config.yaml"
    native.write_text(
        native.read_text(encoding="utf-8").replace("http_port: 6434", "http_port: 6333"),
        encoding="utf-8",
    )
    contacted = []

    class NoContact:
        def status(self, *args, **kwargs):
            contacted.append(True)
            raise AssertionError("Qdrant contattato prima della validazione")

    with pytest.raises(qdrant.QdrantError, match="config Qdrant playground"):
        qdrant.ensure_running(manifest.home, values, ctl=NoContact())
    assert contacted == []


def test_dashboard_qdrant_reads_refuse_unowned_listener_without_contact(
    layout,
    monkeypatch,
):
    manifest, _ = initialize(layout)
    for key, value in session(manifest).items():
        monkeypatch.setenv(key, value)
    direct_contacts = []
    estimates = []

    def no_client(*args, **kwargs):
        direct_contacts.append((args, kwargs))
        raise AssertionError("Client Qdrant contattato")

    monkeypatch.setattr(qdrant, "Client", no_client)
    app = app_mod.create_app(
        manifest.home,
        "test-token",
        8788,
        routers=[api_projects.router, api_jobs.router],
    )
    app.state.estimator = lambda *args, **kwargs: estimates.append(True)
    client = TestClient(
        app,
        base_url="http://127.0.0.1:8788",
        headers={"X-Limet-Token": "test-token"},
        raise_server_exceptions=False,
    )
    projects = client.get("/api/projects")
    assert projects.status_code == 200
    assert all(item["chunk"] is None for item in projects.json()["progetti"])
    estimate = client.get("/api/estimate?project=pg_shop")
    assert estimate.status_code == 503
    assert direct_contacts == []
    assert estimates == []


def test_dashboard_qdrant_stop_waits_for_paused_contact(layout, monkeypatch):
    manifest, _ = initialize(layout)
    for key, value in session(manifest).items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(qdrant, "_owned_playground_qdrant", lambda *args, **kwargs: None)

    class Ctl:
        ESTRANEO = qdrant_ctl.ESTRANEO
        QdrantCtlError = qdrant_ctl.QdrantCtlError

        def __init__(self):
            self.state = qdrant_ctl.ATTIVO
            self.direct_stops = []

        def status(self, qdir, url, managed=True):
            return qdrant_ctl.QdrantStatus(
                self.state,
                url,
                4242 if self.state == qdrant_ctl.ATTIVO else None,
                "1.20.4",
                self.state == qdrant_ctl.ATTIVO,
            )

        def stop(self, qdir, timeout=10):
            self.direct_stops.append(True)
            raise AssertionError("stop Qdrant del playground deve usare ProcessLease")

    ctl = Ctl()
    stable_stops = []

    def stop_stable(home, current):
        assert current.id == manifest.id
        stable_stops.append(True)
        ctl.state = qdrant_ctl.FERMO
        return True

    monkeypatch.setattr(pg, "stop_playground_qdrant", stop_stable)
    app = app_mod.create_app(
        manifest.home,
        "test-token",
        8788,
        routers=[api_system.router],
    )
    app.state.qdrant_ctl = ctl
    request_started = threading.Event()
    responses = []
    errors = []

    def stop_request():
        request_started.set()
        try:
            responses.append(
                api_system.qdrant_action(
                    "stop",
                    SimpleNamespace(app=app),
                )
            )
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=stop_request)
    with qdrant.contact_guard(
        manifest.home,
        config.file_values(manifest.home),
    ):
        worker.start()
        assert request_started.wait(5)
        time.sleep(0.2)
        assert stable_stops == []
    worker.join(10)
    assert not worker.is_alive() and errors == []
    assert stable_stops == [True]
    assert ctl.direct_stops == []
    assert len(responses) == 1 and responses[0]["stato"] == qdrant_ctl.FERMO


def test_playground_rejects_foreign_qdrant_even_if_ready(layout, monkeypatch):
    manifest, _ = initialize(layout)
    for key, value in session(manifest).items():
        monkeypatch.setenv(key, value)
    contacts = []

    class Foreign:
        def status(self, *args, **kwargs):
            return qdrant_ctl.QdrantStatus(
                state=qdrant_ctl.ESTRANEO,
                url=manifest.qdrant_url,
                ready=True,
            )

    monkeypatch.setattr(qdrant, "ready", lambda *args: contacts.append(True) or True)
    qdrant.forget()
    with pytest.raises(qdrant.QdrantError, match="processo estraneo"):
        qdrant.ensure_running(
            manifest.home,
            config.file_values(manifest.home),
            ctl=Foreign(),
        )
    assert contacts == []
