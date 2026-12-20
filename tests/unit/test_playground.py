"""Safety primitives for the isolated playground (0009, U949-U960/U983)."""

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

import pytest

from limet2 import playground as pg


def _hash(label: str) -> str:
    return (label * 64)[:64]


@pytest.fixture
def layout(tmp_path: Path) -> tuple[Path, Path]:
    user = tmp_path / "utente"
    main = user / ".limet2-copilot"
    user.mkdir()
    main.mkdir()
    return user, main


def manifest(layout, state="initializing") -> pg.Manifest:
    user, main = layout
    value = pg.new_manifest(
        pg.default_home(user),
        main,
        "0.3.0",
        {"pg-shop": _hash("a"), "pg-lib": _hash("b")},
    )
    return pg.transition_manifest(value, state) if state != "initializing" else value


def test_default_home_and_target_are_canonical(layout):
    user, main = layout
    home = pg.default_home(user)
    assert home == user / pg.DEFAULT_NAME
    assert pg.validate_target(home, main) == home.resolve()


@pytest.mark.parametrize("state", sorted(pg.MANIFEST_STATES))
def test_manifest_round_trip_and_valid_states(layout, state):
    _, main = layout
    source = manifest(layout)
    allowed = {
        "initializing": "initializing",
        "ready": "ready",
        "resetting": "resetting",
        "removing": "removing",
    }
    if state != "initializing":
        source = pg.transition_manifest(source, state) if state in {"ready", "removing"} else source
        if state == "resetting":
            source = pg.transition_manifest(pg.transition_manifest(source, "ready"), "resetting")
    assert source.state == allowed[state]
    pg.save_manifest(source.home, source, main)
    assert pg.load_manifest(source.home, main) == source


def test_manifest_rejects_unknown_missing_and_invalid_fields(layout):
    base = manifest(layout).to_dict()
    cases = [
        base | {"schema_version": True},
        base | {"schema_version": 1.0},
        base | {"schema_version": 99},
        base | {"state": "done"},
        base | {"phase": 3},
        base | {"id": "../bad"},
        base | {"sample_hashes": {"pg-shop": "0" * 64}},
        base | {"qdrant": {"url": "http://127.0.0.1:6333", "port": 6434, "storage": base["qdrant"]["storage"], "pid": base["qdrant"]["pid"]}},
        base | {"workspace": str(Path(base["home"]).parent / "outside")},
        base | {"workspace": base["home"]},
        base | {"qdrant": base["qdrant"] | {"storage": str(Path(base["home"]).parent / "outside-storage")}},
        base | {"qdrant": base["qdrant"] | {"port": 6434.0}},
        base | {"dashboard": {"port": 8787, "state": base["dashboard"]["state"]}},
        base | {"dashboard": {"port": 8788.0, "state": base["dashboard"]["state"]}},
        base | {"extra": True},
    ]
    for data in cases:
        with pytest.raises(pg.PlaygroundError):
            pg.parse_manifest(data, Path(data["home"]), Path(data["main_home"]))
    missing = dict(base)
    missing.pop("qdrant")
    with pytest.raises(pg.PlaygroundError, match="obbligatorio"):
        pg.parse_manifest(missing, Path(base["home"]), Path(base["main_home"]))


def test_manifest_file_cannot_be_unreadable_or_replaced(layout):
    source = manifest(layout)
    p = pg.paths(source.home)
    p.home.mkdir()
    p.manifest.write_text("{bad json", encoding="utf-8")
    with pytest.raises(pg.PlaygroundError, match="JSON non valido"):
        pg.load_manifest(source.home, source.main_home)
    p.manifest.unlink()
    p.manifest.mkdir()
    with pytest.raises(pg.PlaygroundError, match="non leggibile"):
        pg.load_manifest(source.home, source.main_home)


def test_transitions_are_fail_closed(layout):
    source = manifest(layout)
    with pytest.raises(pg.PlaygroundError):
        pg.transition_manifest(source, "resetting")
    ready = pg.transition_manifest(source, "ready")
    resetting = pg.transition_manifest(ready, "resetting")
    assert pg.transition_manifest(resetting, "ready").state == "ready"
    with pytest.raises(pg.PlaygroundError):
        pg.transition_manifest(pg.transition_manifest(ready, "removing"), "ready")


def test_target_rejects_main_home_alias_and_overlap(layout, tmp_path):
    _, main = layout
    with pytest.raises(pg.PlaygroundError, match="sovrappongono"):
        pg.validate_target(main, main)
    with pytest.raises(pg.PlaygroundError, match="sovrappongono"):
        pg.validate_target(main / "nested", main)
    with pytest.raises(pg.PlaygroundError, match="sovrappongono"):
        pg.validate_target(tmp_path, main)
    outside = tmp_path / "parent"
    outside.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(main, target_is_directory=True)
    except OSError:
        pytest.skip("symlink non disponibile")
    with pytest.raises(pg.PlaygroundError):
        pg.validate_target(alias, main)


def test_target_rejects_relative_and_noncanonical(layout):
    _, main = layout
    with pytest.raises(pg.PlaygroundError, match="relativa"):
        pg.validate_target(Path(".limet2-copilot-playground"), main)
    weird = main.parent / "." / pg.DEFAULT_NAME
    assert weird == main.parent / pg.DEFAULT_NAME
    assert pg.validate_target(weird, main)


def test_target_rejects_reparse_even_when_resolve_matches(layout, monkeypatch):
    user, main = layout
    target = pg.default_home(user)
    target.mkdir()
    real = pg._is_reparse
    monkeypatch.setattr(pg, "_is_reparse", lambda path: path == target or real(path))
    with pytest.raises(pg.PlaygroundError, match="non canonica"):
        pg.validate_target(target, main)


def test_confined_rejects_traversal_and_links(layout):
    user, _ = layout
    home = pg.default_home(user)
    with pytest.raises(pg.PlaygroundError, match="fuori"):
        pg.confined(home, user / "altro")
    with pytest.raises(pg.PlaygroundError, match="fuori"):
        pg.confined(home, home / ".." / "altro")
    home.mkdir()
    outside = user / "outside"
    outside.mkdir()
    link = home / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlink non disponibile")
    with pytest.raises(pg.PlaygroundError, match="fuori"):
        pg.confined(home, link / "state.json")


def test_confined_rejects_reparse_without_platform_symlink(layout, monkeypatch):
    user, _ = layout
    home = pg.default_home(user)
    link = home / "junction"
    link.mkdir(parents=True)
    real = pg._is_reparse
    monkeypatch.setattr(pg, "_is_reparse", lambda path: path == link or real(path))
    with pytest.raises(pg.PlaygroundError, match="collegamento"):
        pg.confined(home, link / "state.json")


def test_mount_boundary_is_rejected(layout, monkeypatch):
    user, main = layout
    home = pg.default_home(user)
    home.mkdir()
    child = home / "mounted"
    child.mkdir()
    def mount_id(path):
        resolved = Path(path).resolve()
        if resolved == home.parent.resolve():
            return 1
        if resolved == home.resolve():
            return 2
        return 3

    mountinfo = layout[0] / "mountinfo"
    mountinfo.write_text("", encoding="utf-8")
    monkeypatch.setattr(pg, "_MOUNT_INFO", mountinfo)
    monkeypatch.setattr(pg, "_linux_mount_id", mount_id)
    with pytest.raises(pg.PlaygroundError, match="mount"):
        pg.validate_target(home, main)
    with pytest.raises(pg.PlaygroundError, match="mount"):
        pg.confined(home, child / "state.json")


def test_confined_rejects_hard_link(layout):
    user, _ = layout
    home = pg.default_home(user)
    home.mkdir()
    outside = user / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    link = home / "linked.txt"
    try:
        os.link(outside, link)
    except OSError:
        pytest.skip("hard link non disponibile")
    with pytest.raises(pg.PlaygroundError, match="hard link"):
        pg.confined(home, link)


def test_lock_is_exclusive_releases_and_recovers_dead_pid(layout):
    home = pg.default_home(layout[0])
    with pg.playground_lock(home, timeout=0.01):
        with pytest.raises(pg.PlaygroundError, match="già in corso"):
            pg.acquire_lock(home, timeout=0.01)
    assert not pg.paths(home).lock.exists()

    lock = pg.paths(home).lock
    lock.mkdir()
    (lock / "state.json").write_text(
        json.dumps({"pid": 999999, "token": "old", "created_at": 0, "home": str(home)}),
        encoding="utf-8",
    )
    handle = pg.acquire_lock(home, timeout=0.01, alive=lambda pid: False, clock=lambda: 0)
    handle.release()

    lock.mkdir()
    (lock / "state.json").write_text("{broken", encoding="utf-8")
    os.utime(lock, (0, 0))
    handle = pg.acquire_lock(home, timeout=0.01, alive=lambda pid: False, clock=lambda: 0)
    handle.release()


def test_release_refuses_someone_elses_lock(layout):
    home = pg.default_home(layout[0])
    handle = pg.acquire_lock(home)
    (pg.paths(home).lock / "state.json").write_text(
        json.dumps({"pid": handle.pid + 1, "token": "foreign"}),
        encoding="utf-8",
    )
    with pytest.raises(pg.PlaygroundError, match="altra operazione"):
        handle.release()
    assert pg.paths(home).lock.is_dir()
    assert (pg.paths(home).lock / "state.json").read_text(encoding="utf-8") == json.dumps(
        {"pid": handle.pid + 1, "token": "foreign"}
    )


def test_release_fails_if_lock_disappears(layout):
    home = pg.default_home(layout[0])
    handle = pg.acquire_lock(home)
    shutil.rmtree(handle.path)
    with pytest.raises(pg.PlaygroundError, match="sparito"):
        handle.release()


def test_concurrent_stale_lock_reclamation_has_one_owner(layout):
    home = pg.default_home(layout[0])
    lock = pg.paths(home).lock
    lock.mkdir()
    (lock / "state.json").write_text(
        json.dumps({"pid": 999999, "token": "old", "created_at": 0, "home": str(home)}),
        encoding="utf-8",
    )
    barrier = threading.Barrier(2)
    successes: list[pg.LockHandle] = []
    failures: list[Exception] = []

    def contender():
        barrier.wait()
        try:
            handle = pg.acquire_lock(
                home,
                timeout=0.05,
                alive=lambda pid: False if pid == 999999 else True,
            )
            successes.append(handle)
            time.sleep(0.1)
            handle.release()
        except Exception as error:  # noqa: BLE001 - collect both thread outcomes
            failures.append(error)

    threads = [threading.Thread(target=contender) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(1)
    assert len(successes) == 1
    assert len(failures) == 1


def test_cross_process_lock_is_serialized(layout):
    home = pg.default_home(layout[0])
    lock = pg.paths(home).lock
    lock.mkdir()
    (lock / "state.json").write_text(
        json.dumps({"pid": 999999, "token": "stale", "created_at": 0, "home": str(home)}),
        encoding="utf-8",
    )
    code = (
        "from pathlib import Path\n"
        "import sys,time\n"
        "from limet2 import playground as pg\n"
        "try:\n"
        " h=pg.acquire_lock(Path(sys.argv[1]), timeout=0.12)\n"
        "except pg.PlaygroundError:\n"
        " sys.exit(7)\n"
        "print('acquired', flush=True)\n"
        "time.sleep(0.35)\n"
        "h.release()\n"
    )
    env = os.environ.copy()
    lib = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "lib"
    env["PYTHONPATH"] = str(lib) + os.pathsep + env.get("PYTHONPATH", "")
    children = [
        subprocess.Popen(
            [sys.executable, "-c", code, str(home)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        for _ in range(2)
    ]
    results = []
    for child in children:
        out, err = child.communicate(timeout=5)
        results.append((child.returncode, out.strip(), err.strip()))
    assert sorted(code for code, _, _ in results) == [0, 7], results
    assert sum(out == "acquired" for _, out, _ in results) == 1, results
    assert not lock.exists()


def test_unknown_lock_owner_fails_closed(layout):
    home = pg.default_home(layout[0])
    lock = pg.paths(home).lock
    lock.mkdir()
    (lock / "state.json").write_text(
        json.dumps({"pid": 1234, "token": "unknown", "created_at": time.time(), "home": str(home)}),
        encoding="utf-8",
    )
    with pytest.raises(pg.PlaygroundError, match="già in corso"):
        pg.acquire_lock(home, timeout=0.01, alive=lambda pid: None)


def test_lock_from_other_home_is_not_reclaimed(layout):
    user, _ = layout
    home = pg.default_home(user)
    lock = pg.paths(home).lock
    lock.mkdir()
    (lock / "state.json").write_text(
        json.dumps({"pid": 999999, "token": "foreign-home", "created_at": time.time(), "home": str(user / "other")}),
        encoding="utf-8",
    )
    with pytest.raises(pg.PlaygroundError, match="già in corso"):
        pg.acquire_lock(home, timeout=0.01, alive=lambda pid: False)


def test_guard_lock_cannot_be_a_link(layout, monkeypatch):
    home = pg.default_home(layout[0])
    guard = pg.paths(home).guard
    guard.write_text("\0", encoding="utf-8")
    real = pg._is_reparse
    monkeypatch.setattr(pg, "_is_reparse", lambda path: path == guard or real(path))
    with pytest.raises(pg.PlaygroundError, match="collegamento"):
        pg.acquire_lock(home, timeout=0.01)


def test_guard_lock_cannot_be_a_hard_link(layout):
    user, _ = layout
    home = pg.default_home(user)
    protected = user / "protected"
    protected.write_text("unchanged", encoding="utf-8")
    guard = pg.paths(home).guard
    try:
        os.link(protected, guard)
    except OSError:
        pytest.skip("hard link non disponibile")
    with pytest.raises(pg.PlaygroundError, match="hard link"):
        pg.acquire_lock(home, timeout=0.01)
    assert protected.read_text(encoding="utf-8") == "unchanged"


def test_remove_marker_and_recovery_matrix(layout):
    source = manifest(layout)
    marker = pg.new_remove_marker(source)
    p = pg.paths(source.home)
    pg.save_remove_marker(source.home, marker)
    assert pg.load_remove_marker(source.home) == marker
    expected = [
        ("prepared", True, False, "rename"),
        ("prepared", False, True, "delete"),
        ("deleting", False, True, "delete"),
        ("deleting", False, False, "finalize"),
        ("finalized", False, False, "finalize"),
    ]
    for phase, target, tombstone, action in expected:
        assert pg.remove_recovery_action(
            pg.RemoveMarker(
                pg.SCHEMA_VERSION,
                phase,
                marker.target,
                marker.tombstone,
                marker.manifest_id,
            ),
            target_exists=target,
            tombstone_exists=tombstone,
        ) == action
    with pytest.raises(pg.PlaygroundError, match="inconsistente"):
        pg.remove_recovery_action(marker, target_exists=True, tombstone_exists=True)
    with pytest.raises(pg.PlaygroundError, match="inconsistente"):
        pg.remove_recovery_action(marker, target_exists=False, tombstone_exists=False)
    assert str(marker.tombstone.parent) == str(p.home.parent)


def test_remove_recovery_rejects_dangling_or_linked_entries(layout, monkeypatch):
    marker = pg.new_remove_marker(manifest(layout))
    monkeypatch.setattr(pg, "_lexists", lambda path: Path(path) == marker.target)
    monkeypatch.setattr(pg, "_is_reparse", lambda path: Path(path) == marker.target)
    with pytest.raises(pg.PlaygroundError, match="collegamento"):
        pg.remove_recovery_action(marker)


def test_remove_marker_rejects_mounted_tombstone(layout, monkeypatch):
    source = manifest(layout)
    marker = pg.new_remove_marker(source)
    mountinfo = layout[0] / "mountinfo"
    mountinfo.write_text("", encoding="utf-8")
    monkeypatch.setattr(pg, "_MOUNT_INFO", mountinfo)
    monkeypatch.setattr(
        pg,
        "_linux_mount_id",
        lambda path: 1 if Path(path).resolve() == marker.target.parent.resolve() else 2,
    )
    with pytest.raises(pg.PlaygroundError, match="mount"):
        pg.parse_remove_marker(marker.to_dict(), marker.target)


def test_remove_marker_rejects_foreign_paths(layout, tmp_path):
    source = manifest(layout)
    base = pg.new_remove_marker(source).to_dict()
    base["target"] = str(tmp_path / "altro")
    with pytest.raises(pg.PlaygroundError, match="percorso"):
        pg.parse_remove_marker(base, source.home)
    for bad in (True, 1.0, 99):
        base = pg.new_remove_marker(source).to_dict() | {"schema_version": bad}
        with pytest.raises(pg.PlaygroundError, match="schema_version"):
            pg.parse_remove_marker(base, source.home)
    base = pg.new_remove_marker(source).to_dict() | {"target": "relativo"}
    with pytest.raises(pg.PlaygroundError, match="assoluti"):
        pg.parse_remove_marker(base, source.home)
    base = pg.new_remove_marker(source).to_dict()
    base["tombstone"] = str(tmp_path / "tombstone")
    with pytest.raises(pg.PlaygroundError, match="percorso"):
        pg.parse_remove_marker(base, source.home)


@pytest.mark.parametrize(
    "kind,relative",
    [
        ("qdrant", Path("qdrant") / "1.2.3" / "qdrant.exe"),
        ("venv", Path("venv") / "Scripts" / "python.exe"),
    ],
)
def test_process_record_must_be_inside_playground_and_match_pid(layout, kind, relative):
    source = manifest(layout)
    exe = source.home / relative
    started = datetime.fromisoformat("2026-12-20T09:00:00+00:00")
    record = {
        "pid": 1234,
        "exe": str(exe),
        "home": str(source.home),
        "started": started.isoformat(),
        "cwd": str(source.home / kind),
    }
    start = lambda pid: started.timestamp()
    cwd = lambda pid: source.home / kind
    assert pg.assert_owned_process(
        record,
        source.home,
        source.home / kind,
        process_exe=lambda pid: str(exe),
        process_start=start,
        process_working_dir=cwd,
    ) == (1234, exe)
    foreign = source.home.parent / "foreign.exe"
    with pytest.raises(pg.PlaygroundError, match="fuori"):
        pg.assert_owned_process(
            record | {"exe": str(foreign)},
            source.home,
            source.home / kind,
            process_exe=lambda pid: str(foreign),
            process_start=start,
            process_working_dir=cwd,
        )
    with pytest.raises(pg.PlaygroundError, match="non appartiene"):
        pg.assert_owned_process(
            record,
            source.home,
            source.home / kind,
            process_exe=lambda pid: str(exe) + ".other",
            process_start=start,
            process_working_dir=cwd,
        )
    with pytest.raises(pg.PlaygroundError, match="home"):
        pg.assert_owned_process(
            record | {"home": str(source.home.parent / "other")},
            source.home,
            source.home / kind,
            process_exe=lambda pid: str(exe),
            process_start=start,
            process_working_dir=cwd,
        )
    with pytest.raises(pg.PlaygroundError, match="istante di avvio diverso"):
        pg.assert_owned_process(
            record,
            source.home,
            source.home / kind,
            process_exe=lambda pid: str(exe),
            process_start=lambda pid: started.timestamp() + 10,
            process_working_dir=cwd,
        )
    with pytest.raises(pg.PlaygroundError, match="non verificabile"):
        pg.assert_owned_process(
            record,
            source.home,
            source.home / kind,
            process_exe=lambda pid: str(exe),
            process_start=lambda pid: None,
            process_working_dir=cwd,
        )
    with pytest.raises(pg.PlaygroundError, match="cwd diversa"):
        pg.assert_owned_process(
            record,
            source.home,
            source.home / kind,
            process_exe=lambda pid: str(exe),
            process_start=start,
            process_working_dir=lambda pid: source.home / "other",
        )
    with pytest.raises(pg.PlaygroundError, match="canonico"):
        pg.assert_owned_process(
            record | {"exe": f"{source.home / kind / '..' / relative.name}"},
            source.home,
            source.home / kind,
            process_exe=start,
            process_start=start,
            process_working_dir=cwd,
        )


def test_process_record_rejects_missing_invalid_bool_and_link(layout):
    source = manifest(layout)
    exe = source.home / "qdrant" / "qdrant.exe"
    valid = {
        "pid": 1,
        "exe": str(exe),
        "home": str(source.home),
        "started": "2026-12-20T09:00:00+00:00",
        "cwd": str(source.home / "qdrant"),
    }
    for record in (
        None,
        [],
        valid | {"pid": True},
        valid | {"exe": ""},
        valid | {"pid": 0},
        {"pid": 1, "exe": str(exe)},
        valid | {"started": "not-a-date"},
        valid | {"started": "2026-12-20"},
        valid | {"cwd": "relativa"},
    ):
        with pytest.raises(pg.PlaygroundError):
            pg.assert_owned_process(
                record,
                source.home,
                source.home / "qdrant",
                process_exe=lambda pid: str(exe),
                process_start=lambda pid: datetime.fromisoformat(valid["started"]).timestamp(),
                process_working_dir=lambda pid: source.home / "qdrant",
            )


def test_process_record_file_is_strict(layout):
    path = manifest(layout).home / "state.json"
    path.parent.mkdir()
    with pytest.raises(pg.PlaygroundError, match="mancante"):
        pg.read_process_record(path)
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(pg.PlaygroundError, match="non valido"):
        pg.read_process_record(path)


def test_current_process_identity_is_readable():
    assert pg.process_started(os.getpid()) is not None
    cwd = pg.process_cwd(os.getpid())
    assert cwd is not None
    assert pg.same_path(cwd, Path.cwd().resolve())


def test_persisted_process_formats_are_normalized(layout):
    source = manifest(layout)
    qdrant = pg.normalize_process_record(
        {
            "pid": 10,
            "exe": str(source.home / "qdrant" / "1.2.3" / "qdrant.exe"),
            "started": "2026-12-20T09:00:00+00:00",
        },
        source.home,
        kind="qdrant",
    )
    assert qdrant["home"] == str(source.home)
    assert qdrant["cwd"] == str(source.home / "qdrant")
    assert qdrant["started"].endswith("+00:00")

    python = source.home / "venv" / "Scripts" / "python.exe"
    dashboard = pg.normalize_process_record(
        {
            "pid": 11,
            "port": 8788,
            "token": "secret-token",
            "started": "2026-12-20T09:00:01+00:00",
            "avvio": "2099-01-01T00:00:00+00:00",
        },
        source.home,
        kind="dashboard",
        executable=python,
    )
    assert dashboard == {
        "pid": 11,
        "exe": str(python),
        "home": str(source.home),
        "started": "2026-12-20T09:00:01+00:00",
        "cwd": str(source.home),
    }
    with pytest.raises(pg.PlaygroundError, match="process start"):
        pg.normalize_process_record(
            {
                "pid": 11,
                "port": 8788,
                "token": "secret-token",
                "avvio": "2026-12-20T09:00:01+00:00",
            },
            source.home,
            kind="dashboard",
            executable=python,
        )


def test_external_python_requires_exact_allowed_executable(layout):
    source = manifest(layout)
    external = layout[0].parent / "python.exe"
    external.write_text("x", encoding="utf-8")
    started = datetime.fromisoformat("2026-12-20T09:00:00+00:00")
    record = {
        "pid": 20,
        "exe": str(external.resolve()),
        "home": str(source.home),
        "started": started.isoformat(),
        "cwd": str(source.home),
    }
    assert pg.assert_owned_process(
        record,
        source.home,
        external.resolve(),
        process_exe=lambda pid: str(external.resolve()),
        process_start=lambda pid: started.timestamp(),
        process_working_dir=lambda pid: source.home,
    ) == (20, external.resolve())
    with pytest.raises(pg.PlaygroundError, match="fuori"):
        pg.assert_owned_process(
            record,
            source.home,
            external.resolve().parent,
            process_exe=lambda pid: str(external.resolve()),
            process_start=lambda pid: started.timestamp(),
            process_working_dir=lambda pid: source.home,
        )


@pytest.mark.parametrize("port", [6434, 8788])
def test_port_preflight_only_accepts_valid_free_port(port):
    assert pg.require_free_port(port, probe=lambda value: value == port) is None
    with pytest.raises(pg.PlaygroundError, match="occupata"):
        pg.require_free_port(port, probe=lambda value: False)
    for port in (True, 100, 65536, "6434"):
        with pytest.raises(pg.PlaygroundError, match="non valida"):
            pg.require_free_port(port, probe=lambda port: True)
