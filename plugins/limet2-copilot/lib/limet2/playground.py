"""Safe state, path and process primitives for the isolated playground.

This module intentionally contains no lifecycle commands.  Init, reset and remove
will build on these guards in T132; the guards stay independently testable and use
only the standard library plus existing LIMET2 modules.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
import uuid
import ctypes
import threading
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterator, Mapping

from limet2 import qdrant_ctl
from limet2.fsutil import atomic_write_text

DEFAULT_NAME = ".limet2-copilot-playground"
MANIFEST_NAME = "playground.json"
REMOVE_MARKER_NAME = ".limet2-copilot-playground.removing.json"
SCHEMA_VERSION = 1
QDRANT_PORT = 6434
DASHBOARD_PORT = 8788
MANIFEST_STATES = frozenset({"initializing", "ready", "resetting", "removing"})
REMOVE_PHASES = ("prepared", "deleting", "finalized")
LOCK_TIMEOUT = 2.0
LOCK_POLL = 0.02
LOCK_STALE = 30.0
PROCESS_START_TOLERANCE = 1.1
_MOUNT_INFO = Path("/proc/self/mountinfo")
_THREAD_GUARDS: dict[str, threading.Lock] = {}
_THREAD_GUARDS_LOCK = threading.Lock()

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TOP_KEYS = frozenset(
    {
        "schema_version",
        "id",
        "state",
        "phase",
        "plugin_version",
        "home",
        "main_home",
        "initialized_at",
        "last_reset_at",
        "sample_hashes",
        "workspace",
        "venv",
        "qdrant",
        "dashboard",
    }
)


class PlaygroundError(Exception):
    """The playground state or operation is not safe to use."""


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def default_home(user_home: Path | str | None = None) -> Path:
    base = Path(user_home).expanduser() if user_home is not None else Path.home()
    return Path(os.path.abspath(base / DEFAULT_NAME))


def canonical(path: Path | str) -> Path:
    value = Path(path).expanduser()
    if not value.is_absolute():
        raise PlaygroundError(f"percorso relativo non ammesso: {value}")
    return Path(os.path.realpath(value))


def same_path(left: Path | str, right: Path | str) -> bool:
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(os.path.abspath(right))


def canonical_spelling(path: Path | str) -> bool:
    raw = os.fspath(Path(path))
    return Path(raw).is_absolute() and os.path.normpath(raw) == raw


def _lexists(path: Path | str) -> bool:
    return os.path.lexists(path)


def _same_file(left: Path | str, right: Path | str) -> bool:
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def _is_reparse(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        is_junction = getattr(path, "is_junction", None)
        return bool(is_junction and is_junction())
    except OSError:
        return False


def _has_overlap(left: Path, right: Path) -> bool:
    return left == right or left in right.parents or right in left.parents


def _mount_unescape(value: str) -> str:
    def replace(match: re.Match) -> str:
        return chr(int(match.group(1), 8))

    return re.sub(r"\\([0-7]{3})", replace, value)


def _linux_mount_id(path: Path | str) -> int | None:
    if os.name == "nt" or not _MOUNT_INFO.is_file():
        return None
    try:
        raw = Path(path)
        probe = raw if raw.exists() else raw.parent
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        target = canonical(probe)
        best: tuple[int, int] | None = None
        for line in _MOUNT_INFO.read_text(encoding="utf-8", errors="strict").splitlines():
            fields = line.split()
            if len(fields) < 6:
                continue
            try:
                mount = canonical(_mount_unescape(fields[4]))
                target.relative_to(mount)
            except (ValueError, OSError, PlaygroundError):
                continue
            score = len(mount.parts)
            if best is None or score > best[0]:
                best = (score, int(fields[0]))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return best[1] if best else None


def _crosses_mount(base: Path | str, candidate: Path | str) -> bool:
    base_mount = _linux_mount_id(base)
    candidate_mount = _linux_mount_id(candidate)
    if sys.platform.startswith("linux") and (
        not _MOUNT_INFO.is_file() or base_mount is None or candidate_mount is None
    ):
        return True
    if base_mount is not None and candidate_mount is not None:
        return base_mount != candidate_mount
    if os.name != "nt":
        try:
            base_existing = Path(base)
            candidate_existing = Path(candidate)
            while not base_existing.exists() and base_existing != base_existing.parent:
                base_existing = base_existing.parent
            while not candidate_existing.exists() and candidate_existing != candidate_existing.parent:
                candidate_existing = candidate_existing.parent
            return candidate_existing.stat().st_dev != base_existing.stat().st_dev
        except OSError:
            return False
    return False


def _process_started_windows(pid: int) -> float | None:
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    k32.GetProcessTimes.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL
    process = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        return None
    try:
        creation = wintypes.FILETIME()
        exited = wintypes.FILETIME()
        kernel = wintypes.FILETIME()
        user = wintypes.FILETIME()
        if not k32.GetProcessTimes(
            process, ctypes.byref(creation), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)
        ):
            return None
        ticks = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
        return ticks / 10_000_000 - 11_644_473_600
    finally:
        k32.CloseHandle(process)


def _process_started_posix(pid: int) -> float | None:
    stat_path = Path(f"/proc/{pid}/stat")
    uptime_path = Path("/proc/uptime")
    try:
        raw = stat_path.read_text(encoding="ascii")
        close = raw.rfind(")")
        fields = raw[close + 2 :].split()
        start_ticks = int(fields[19])  # field 22: after pid and comm
        hz = int(os.sysconf("SC_CLK_TCK"))
        uptime = float(uptime_path.read_text(encoding="ascii").split()[0])
        return time.time() - uptime + start_ticks / hz
    except (OSError, ValueError, IndexError, AttributeError):
        return None


def process_started(pid: int) -> float | None:
    """Unix timestamp at which a PID was created, or None when unknown."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    return _process_started_windows(pid) if os.name == "nt" else _process_started_posix(pid)


def _process_cwd_windows(pid: int) -> Path | None:
    """Read CurrentDirectory from the PEB of a 64-bit Windows process."""
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        return None
    from ctypes import wintypes

    class ProcessBasicInformation(ctypes.Structure):
        _fields_ = [
            ("Reserved1", ctypes.c_void_p),
            ("PebBaseAddress", ctypes.c_void_p),
            ("Reserved2", ctypes.c_void_p * 2),
            ("UniqueProcessId", ctypes.c_size_t),
            ("Reserved3", ctypes.c_void_p),
        ]

    class UnicodeString64(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.USHORT),
            ("MaximumLength", wintypes.USHORT),
            ("Buffer", ctypes.c_void_p),
        ]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.ReadProcessMemory.argtypes = [
        wintypes.HANDLE,
        wintypes.LPCVOID,
        wintypes.LPVOID,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    k32.ReadProcessMemory.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    ntdll.NtQueryInformationProcess.argtypes = [
        wintypes.HANDLE,
        wintypes.ULONG,
        ctypes.POINTER(ProcessBasicInformation),
        wintypes.ULONG,
        ctypes.POINTER(wintypes.ULONG),
    ]
    ntdll.NtQueryInformationProcess.restype = wintypes.LONG
    process = k32.OpenProcess(0x0400 | 0x0010, False, pid)  # QUERY_INFORMATION | VM_READ
    if not process:
        return None
    try:
        basic = ProcessBasicInformation()
        returned = wintypes.ULONG()
        status = ntdll.NtQueryInformationProcess(
            process, 0, ctypes.byref(basic), ctypes.sizeof(basic), ctypes.byref(returned)
        )
        if status != 0 or not basic.PebBaseAddress:
            return None
        process_parameters = ctypes.c_void_p()
        read = ctypes.c_size_t()
        params_address = basic.PebBaseAddress + 0x20
        if not k32.ReadProcessMemory(
            process,
            params_address,
            ctypes.byref(process_parameters),
            ctypes.sizeof(process_parameters),
            ctypes.byref(read),
        ) or read.value != ctypes.sizeof(process_parameters) or not process_parameters.value:
            return None
        current_dir = UnicodeString64()
        current_dir_address = process_parameters.value + 0x38
        if not k32.ReadProcessMemory(
            process,
            current_dir_address,
            ctypes.byref(current_dir),
            ctypes.sizeof(current_dir),
            ctypes.byref(read),
        ) or read.value != ctypes.sizeof(current_dir):
            return None
        length = int(current_dir.Length)
        if length <= 0 or length > 16_384 or length % 2 or not current_dir.Buffer:
            return None
        raw = ctypes.create_string_buffer(length)
        if not k32.ReadProcessMemory(
            process, current_dir.Buffer, raw, length, ctypes.byref(read)
        ) or read.value != length:
            return None
        return canonical(raw.raw[: read.value].decode("utf-16-le"))
    except (OSError, UnicodeDecodeError, ValueError, PlaygroundError):
        return None
    finally:
        k32.CloseHandle(process)


def process_alive_known(pid: int) -> bool | None:
    """True/False when process existence is known; None means access/identity is unknown."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    if os.name == "nt":
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        process = k32.OpenProcess(0x1000, False, pid)
        if process:
            k32.CloseHandle(process)
            return True
        error = ctypes.get_last_error()
        return None if error == 5 else False  # ERROR_ACCESS_DENIED is unknown
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return None
    return True


def validate_target(target: Path | str, main_home: Path | str) -> Path:
    """Reject aliases and ancestor/descendant overlap with the real data home."""
    raw = Path(target).expanduser()
    if not raw.is_absolute():
        raise PlaygroundError(f"home playground relativa non ammessa: {raw}")
    raw = Path(os.path.abspath(raw))
    resolved = canonical(raw)
    if _is_reparse(raw) or not same_path(raw, resolved):
        raise PlaygroundError(f"home playground non canonica o collegata: {raw}")
    parent = raw.parent
    while parent != parent.parent:
        if _is_reparse(parent) and not same_path(parent, canonical(parent)):
            raise PlaygroundError(f"componente collegata nel percorso playground: {parent}")
        parent = parent.parent
    main = canonical(main_home)
    if _has_overlap(resolved, main) or _same_file(raw, main):
        raise PlaygroundError(
            f"home playground e home principale si sovrappongono: {resolved} / {main}"
        )
    main_parent_mount = _linux_mount_id(Path(main_home).parent)
    target_parent_mount = _linux_mount_id(raw.parent)
    if (
        main_parent_mount is not None
        and target_parent_mount is not None
        and main_parent_mount != target_parent_mount
    ):
        raise PlaygroundError(f"home playground è su un mount diverso dalla home principale: {raw}")
    if _crosses_mount(Path(main_home).parent, raw.parent):
        raise PlaygroundError(f"home playground è su un mount diverso dalla home principale: {raw}")
    if raw.exists() and _crosses_mount(raw.parent, raw):
        raise PlaygroundError(f"home playground attraversa un mount: {raw}")
    return resolved


def confined(home: Path | str, candidate: Path | str, *, label: str = "percorso") -> Path:
    """Return a canonical child; reject relative paths, traversal and reparse points."""
    base_raw = Path(home)
    raw = Path(candidate)
    if not base_raw.is_absolute() or not raw.is_absolute():
        raise PlaygroundError(f"{label} deve essere assoluto: {candidate}")
    base_raw = Path(os.path.abspath(base_raw))
    raw = Path(os.path.abspath(raw))
    try:
        raw.relative_to(base_raw)
    except ValueError:
        raise PlaygroundError(f"{label} fuori dalla home playground: {candidate}") from None
    base = canonical(base_raw)
    target = canonical(raw)
    try:
        target.relative_to(base)
    except ValueError:
        raise PlaygroundError(f"{label} risolve fuori dalla home playground: {candidate}") from None
    current = raw
    while True:
        if current.exists() and _is_reparse(current):
            raise PlaygroundError(f"{label} attraversa un collegamento: {current}")
        if current == base_raw:
            break
        try:
            current = current.parent
        except OSError:
            raise PlaygroundError(f"{label} non verificabile: {candidate}") from None
        if current == current.parent and current != base_raw:
            raise PlaygroundError(f"{label} fuori dalla home playground: {candidate}")
    if _crosses_mount(base_raw, raw):
        raise PlaygroundError(f"{label} attraversa un mount non ammesso: {candidate}")
    if raw.exists() and raw.is_file():
        try:
            if raw.stat().st_nlink != 1:
                raise PlaygroundError(f"{label} è un hard link non ammesso: {candidate}")
        except OSError as e:
            raise PlaygroundError(f"{label} non verificabile: {e}") from None
    return target


@dataclass(frozen=True)
class PlaygroundPaths:
    home: Path
    manifest: Path
    lock: Path
    guard: Path
    remove_marker: Path

    def tombstone(self, manifest_id: str) -> Path:
        if not valid_id(manifest_id):
            raise PlaygroundError("identificatore del manifest non valido")
        return self.home.parent / f"{self.home.name}.removing-{manifest_id}"


def paths(home: Path | str) -> PlaygroundPaths:
    raw = Path(home)
    if not raw.is_absolute():
        raise PlaygroundError(f"home playground assoluta richiesta: {raw}")
    root = Path(os.path.abspath(raw))
    return PlaygroundPaths(
        home=root,
        manifest=root / MANIFEST_NAME,
        lock=root.parent / f"{root.name}.lock",
        guard=root.parent / f"{root.name}.guard",
        remove_marker=root.parent / REMOVE_MARKER_NAME,
    )


def valid_id(value: object) -> bool:
    return isinstance(value, str) and bool(_ID_RE.fullmatch(value))


def _timestamp(value: object, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise PlaygroundError(f"manifest: {field} non valido")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise PlaygroundError(f"manifest: {field} non è una data ISO") from None
    return value


@dataclass(frozen=True)
class Manifest:
    schema_version: int
    id: str
    state: str
    phase: str | None
    plugin_version: str
    home: Path
    main_home: Path
    initialized_at: str
    last_reset_at: str | None
    sample_hashes: Mapping[str, str]
    workspace: Path
    venv: Path
    qdrant_url: str
    qdrant_port: int
    qdrant_storage: Path
    qdrant_pid: Path
    dashboard_port: int
    dashboard_state: Path

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "id": self.id,
            "state": self.state,
            "phase": self.phase,
            "plugin_version": self.plugin_version,
            "home": os.fspath(self.home),
            "main_home": os.fspath(self.main_home),
            "initialized_at": self.initialized_at,
            "last_reset_at": self.last_reset_at,
            "sample_hashes": dict(self.sample_hashes),
            "workspace": os.fspath(self.workspace),
            "venv": os.fspath(self.venv),
            "qdrant": {
                "url": self.qdrant_url,
                "port": self.qdrant_port,
                "storage": os.fspath(self.qdrant_storage),
                "pid": os.fspath(self.qdrant_pid),
            },
            "dashboard": {
                "port": self.dashboard_port,
                "state": os.fspath(self.dashboard_state),
            },
        }


def new_manifest(
    home: Path | str,
    main_home: Path | str,
    plugin_version: str,
    sample_hashes: Mapping[str, str],
) -> Manifest:
    home_path = validate_target(home, main_home)
    if not isinstance(plugin_version, str) or not plugin_version.strip():
        raise PlaygroundError("manifest: versione plugin mancante")
    hashes = dict(sample_hashes)
    if set(hashes) != {"pg-shop", "pg-lib"} or any(
        not isinstance(value, str) or not _SHA256_RE.fullmatch(value) for value in hashes.values()
    ):
        raise PlaygroundError("manifest: sample_hashes deve contenere pg-shop e pg-lib con SHA-256")
    stamp = now_iso()
    return Manifest(
        schema_version=SCHEMA_VERSION,
        id=uuid.uuid4().hex,
        state="initializing",
        phase="created",
        plugin_version=plugin_version,
        home=home_path,
        main_home=canonical(main_home),
        initialized_at=stamp,
        last_reset_at=None,
        sample_hashes=hashes,
        workspace=home_path / "workspace",
        venv=home_path / "venv",
        qdrant_url=f"http://127.0.0.1:{QDRANT_PORT}",
        qdrant_port=QDRANT_PORT,
        qdrant_storage=home_path / "qdrant" / "storage",
        qdrant_pid=home_path / "qdrant" / "qdrant.pid",
        dashboard_port=DASHBOARD_PORT,
        dashboard_state=home_path / "cache" / "dashboard.json",
    )


def _path_value(obj: Mapping, key: str) -> Path:
    value = obj.get(key)
    if not isinstance(value, str) or not value:
        raise PlaygroundError(f"manifest: {key} mancante")
    path = Path(value)
    if not path.is_absolute():
        raise PlaygroundError(f"manifest: {key} deve essere assoluto")
    return path


def parse_manifest(data: object, home: Path | str, main_home: Path | str) -> Manifest:
    if not isinstance(data, dict):
        raise PlaygroundError("manifest: la radice deve essere un oggetto")
    extra = set(data) - _TOP_KEYS
    if extra:
        raise PlaygroundError(f"manifest: campi sconosciuti: {', '.join(sorted(extra))}")
    try:
        schema_version = data["schema_version"]
        ident = data["id"]
        state = data["state"]
        phase = data["phase"]
        plugin_version = data["plugin_version"]
        raw_home = _path_value(data, "home")
        raw_main = _path_value(data, "main_home")
        initialized_at = _timestamp(data.get("initialized_at"), "initialized_at")
        last_reset = data.get("last_reset_at")
        if last_reset is not None:
            last_reset = _timestamp(last_reset, "last_reset_at")
        samples = data["sample_hashes"]
        workspace = _path_value(data, "workspace")
        venv = _path_value(data, "venv")
        qdrant = data["qdrant"]
        dashboard = data["dashboard"]
    except KeyError as e:
        raise PlaygroundError(f"manifest: campo obbligatorio mancante: {e.args[0]}") from None
    if type(schema_version) is not int or schema_version != SCHEMA_VERSION:
        raise PlaygroundError(f"manifest: schema_version non supportata: {schema_version!r}")
    if not valid_id(ident):
        raise PlaygroundError("manifest: id non valido")
    if not isinstance(state, str) or state not in MANIFEST_STATES:
        raise PlaygroundError(f"manifest: stato non valido: {state!r}")
    if phase is not None and not isinstance(phase, str):
        raise PlaygroundError("manifest: phase non valida")
    if not isinstance(plugin_version, str) or not plugin_version:
        raise PlaygroundError("manifest: versione plugin non valida")
    expected_home = validate_target(home, main_home)
    expected_main = canonical(main_home)
    if (
        not canonical_spelling(raw_home)
        or not canonical_spelling(raw_main)
        or not same_path(raw_home, expected_home)
        or not same_path(raw_main, expected_main)
    ):
        raise PlaygroundError("manifest: home/ main_home non corrispondono alla destinazione")
    if not isinstance(samples, dict) or set(samples) != {"pg-shop", "pg-lib"}:
        raise PlaygroundError("manifest: sample_hashes incompleti")
    if any(not isinstance(value, str) or not _SHA256_RE.fullmatch(value) for value in samples.values()):
        raise PlaygroundError("manifest: hash campione non valido")
    if not isinstance(qdrant, dict) or set(qdrant) != {"url", "port", "storage", "pid"}:
        raise PlaygroundError("manifest: qdrant incompleto")
    if (
        qdrant.get("url") != f"http://127.0.0.1:{QDRANT_PORT}"
        or type(qdrant.get("port")) is not int
        or qdrant.get("port") != QDRANT_PORT
        or not isinstance(qdrant.get("storage"), str)
        or not isinstance(qdrant.get("pid"), str)
    ):
        raise PlaygroundError("manifest: Qdrant deve essere gestito su 127.0.0.1:6434")
    if (
        not isinstance(dashboard, dict)
        or set(dashboard) != {"port", "state"}
        or type(dashboard.get("port")) is not int
        or dashboard.get("port") != DASHBOARD_PORT
        or not isinstance(dashboard.get("state"), str)
    ):
        raise PlaygroundError("manifest: dashboard deve usare la porta 8788")
    qstorage = Path(qdrant["storage"])
    qpid = Path(qdrant["pid"])
    dstate = Path(dashboard["state"])
    expected_paths = {
        "workspace": expected_home / "workspace",
        "venv": expected_home / "venv",
        "storage": expected_home / "qdrant" / "storage",
        "pid": expected_home / "qdrant" / "qdrant.pid",
        "dashboard": expected_home / "cache" / "dashboard.json",
    }
    roles = {
        "workspace": workspace,
        "venv": venv,
        "storage": qstorage,
        "pid": qpid,
        "dashboard": dstate,
    }
    for name, expected in expected_paths.items():
        actual = roles[name]
        if not same_path(actual, expected):
            raise PlaygroundError(f"manifest: {name} deve essere {expected}")
    workspace = confined(expected_home, workspace, label="manifest workspace")
    venv = confined(expected_home, venv, label="manifest venv")
    qstorage = confined(expected_home, qstorage, label="manifest storage Qdrant")
    qpid = confined(expected_home, qpid, label="manifest pid Qdrant")
    dstate = confined(expected_home, dstate, label="manifest stato dashboard")
    return Manifest(
        schema_version=SCHEMA_VERSION,
        id=ident,
        state=state,
        phase=phase,
        plugin_version=plugin_version,
        home=expected_home,
        main_home=expected_main,
        initialized_at=initialized_at,
        last_reset_at=last_reset,
        sample_hashes=dict(samples),
        workspace=workspace,
        venv=venv,
        qdrant_url=qdrant["url"],
        qdrant_port=QDRANT_PORT,
        qdrant_storage=qstorage,
        qdrant_pid=qpid,
        dashboard_port=DASHBOARD_PORT,
        dashboard_state=dstate,
    )


def load_manifest(home: Path | str, main_home: Path | str) -> Manifest:
    p = paths(home)
    if _is_reparse(p.manifest):
        raise PlaygroundError("playground.json è un collegamento non ammesso")
    try:
        data = json.loads(p.manifest.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise PlaygroundError(f"manifest playground mancante: {p.manifest}") from None
    except (OSError, UnicodeDecodeError) as e:
        raise PlaygroundError(f"manifest playground non leggibile: {e}") from None
    except json.JSONDecodeError as e:
        raise PlaygroundError(f"playground.json:{e.lineno}: JSON non valido: {e.msg}") from None
    return parse_manifest(data, home, main_home)


def save_manifest(home: Path | str, manifest: Manifest, main_home: Path | str) -> None:
    p = paths(home)
    checked = parse_manifest(manifest.to_dict(), home, main_home)
    p.home.mkdir(parents=True, exist_ok=True)
    atomic_write_text(p.manifest, json.dumps(checked.to_dict(), indent=2, ensure_ascii=False) + "\n")


def transition_manifest(manifest: Manifest, state: str, phase: str | None = None) -> Manifest:
    allowed = {
        "initializing": {"ready", "removing"},
        "ready": {"resetting", "removing"},
        "resetting": {"ready", "removing"},
        "removing": {"removing"},
    }
    if state == manifest.state and state == "removing":
        return replace(manifest, phase=phase)
    if state not in allowed.get(manifest.state, set()):
        raise PlaygroundError(f"transizione manifest non ammessa: {manifest.state} -> {state}")
    return replace(manifest, state=state, phase=phase)


@dataclass(frozen=True)
class RemoveMarker:
    schema_version: int
    phase: str
    target: Path
    tombstone: Path
    manifest_id: str

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "phase": self.phase,
            "target": os.fspath(self.target),
            "tombstone": os.fspath(self.tombstone),
            "manifest_id": self.manifest_id,
        }


def new_remove_marker(manifest: Manifest) -> RemoveMarker:
    root = paths(manifest.home)
    return RemoveMarker(
        schema_version=SCHEMA_VERSION,
        phase="prepared",
        target=manifest.home,
        tombstone=root.tombstone(manifest.id),
        manifest_id=manifest.id,
    )


def parse_remove_marker(data: object, home: Path | str) -> RemoveMarker:
    p = paths(home)
    if not isinstance(data, dict) or set(data) != {
        "schema_version",
        "phase",
        "target",
        "tombstone",
        "manifest_id",
    }:
        raise PlaygroundError("marker remove non valido")
    if type(data["schema_version"]) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise PlaygroundError("marker remove: schema_version non supportata")
    phase = data["phase"]
    ident = data["manifest_id"]
    if (
        not isinstance(data["target"], str)
        or not isinstance(data["tombstone"], str)
        or not canonical_spelling(data["target"])
        or not canonical_spelling(data["tombstone"])
    ):
        raise PlaygroundError("marker remove: target/tombstone devono essere assoluti e canonici")
    target = Path(data["target"])
    tombstone = Path(data["tombstone"])
    if phase not in REMOVE_PHASES or not valid_id(ident):
        raise PlaygroundError("marker remove: phase o id non validi")
    expected_tombstone = p.tombstone(ident)
    if (
        not target.is_absolute()
        or not tombstone.is_absolute()
        or not same_path(target, p.home)
        or not same_path(tombstone, expected_tombstone)
    ):
        raise PlaygroundError("marker remove: percorso target/tombstone non ammesso")
    if _has_overlap(canonical(tombstone), canonical(p.home)):
        raise PlaygroundError("marker remove: tombstone sovrapposto alla home")
    if _crosses_mount(p.home.parent, expected_tombstone):
        raise PlaygroundError("marker remove: tombstone attraversa un mount non ammesso")
    for label, path in (("target", p.home), ("tombstone", expected_tombstone)):
        if _lexists(path):
            if _is_reparse(path):
                raise PlaygroundError(f"marker remove: {label} è un collegamento non ammesso")
            if not path.is_dir():
                raise PlaygroundError(f"marker remove: {label} non è una cartella")
    return RemoveMarker(SCHEMA_VERSION, phase, p.home, expected_tombstone, ident)


def load_remove_marker(home: Path | str) -> RemoveMarker | None:
    p = paths(home)
    if _is_reparse(p.remove_marker):
        raise PlaygroundError("marker remove è un collegamento non ammesso")
    if not p.remove_marker.exists():
        return None
    try:
        data = json.loads(p.remove_marker.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PlaygroundError(f"marker remove non leggibile: {e}") from None
    return parse_remove_marker(data, home)


def save_remove_marker(home: Path | str, marker: RemoveMarker) -> None:
    checked = parse_remove_marker(marker.to_dict(), home)
    p = paths(home)
    atomic_write_text(p.remove_marker, json.dumps(checked.to_dict(), indent=2) + "\n")


def remove_recovery_action(
    marker: RemoveMarker,
    *,
    target_exists: bool | None = None,
    tombstone_exists: bool | None = None,
) -> str:
    """Return ``rename``, ``delete`` or ``finalize`` for a valid remove boundary."""
    if _lexists(marker.target) and _is_reparse(marker.target):
        raise PlaygroundError("target remove è un collegamento non ammesso")
    if _lexists(marker.tombstone) and _is_reparse(marker.tombstone):
        raise PlaygroundError("tombstone remove è un collegamento non ammesso")
    target = _lexists(marker.target) if target_exists is None else target_exists
    tombstone = _lexists(marker.tombstone) if tombstone_exists is None else tombstone_exists
    if marker.phase == "prepared":
        if target and not tombstone:
            return "rename"
        if not target and tombstone:
            return "delete"
    elif marker.phase == "deleting":
        if not target and tombstone:
            return "delete"
        if not target and not tombstone:
            return "finalize"
    elif marker.phase == "finalized" and not target and not tombstone:
        return "finalize"
    raise PlaygroundError(
        f"stato remove inconsistente: phase={marker.phase}, target={target}, tombstone={tombstone}"
    )


@dataclass(frozen=True)
class LockHandle:
    path: Path
    guard: Path
    token: str
    pid: int

    def release(self) -> None:
        with _guard_lock(self.guard, timeout=LOCK_TIMEOUT):
            if _is_reparse(self.path) or not self.path.is_dir():
                raise PlaygroundError(f"lock playground sparito durante l'operazione: {self.path}")
            data = _read_lock(self.path)
            if data is None or data.get("token") != self.token or data.get("pid") != self.pid:
                raise PlaygroundError(f"lock playground appartiene a un'altra operazione: {self.path}")
            shutil.rmtree(self.path)


def _read_lock(path: Path) -> dict | None:
    meta = path / "state.json"
    if _is_reparse(path) or not path.is_dir():
        return None
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _remove_any(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


def _open_guard_windows(path: Path):
    """Open a guard file without following a reparse point and reject aliases."""
    import msvcrt
    from ctypes import wintypes

    class ByHandleFileInformation(ctypes.Structure):
        _fields_ = [
            ("dwFileAttributes", wintypes.DWORD),
            ("ftCreationTime", wintypes.FILETIME),
            ("ftLastAccessTime", wintypes.FILETIME),
            ("ftLastWriteTime", wintypes.FILETIME),
            ("dwVolumeSerialNumber", wintypes.DWORD),
            ("nFileSizeHigh", wintypes.DWORD),
            ("nFileSizeLow", wintypes.DWORD),
            ("nNumberOfLinks", wintypes.DWORD),
            ("nFileIndexHigh", wintypes.DWORD),
            ("nFileIndexLow", wintypes.DWORD),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileInformationByHandle.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(ByHandleFileInformation),
    ]
    kernel.GetFileInformationByHandle.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateFileW(
        str(path),
        0x80000000 | 0x40000000,  # GENERIC_READ | GENERIC_WRITE
        0x00000001 | 0x00000002,  # FILE_SHARE_READ | FILE_SHARE_WRITE
        None,
        4,  # OPEN_ALWAYS
        0x80 | 0x00200000,  # FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OPEN_REPARSE_POINT
        None,
    )
    if handle == wintypes.HANDLE(-1).value:
        raise PlaygroundError(f"guard lock playground non apribile: {path}")
    info = ByHandleFileInformation()
    if not kernel.GetFileInformationByHandle(handle, ctypes.byref(info)):
        kernel.CloseHandle(handle)
        raise PlaygroundError(f"guard lock playground non verificabile: {path}")
    if info.dwFileAttributes & 0x00000400 or info.nNumberOfLinks != 1:
        kernel.CloseHandle(handle)
        raise PlaygroundError(f"guard lock playground è reparse o hard link: {path}")
    try:
        fd = msvcrt.open_osfhandle(int(handle), os.O_RDWR)
    except OSError:
        kernel.CloseHandle(handle)
        raise PlaygroundError(f"guard lock playground non convertibile: {path}") from None
    return fd, info


@contextmanager
def _guard_lock(
    path: Path,
    *,
    timeout: float = LOCK_TIMEOUT,
    poll: float = LOCK_POLL,
    clock: Callable[[], float] = time.monotonic,
) -> Iterator[None]:
    """Serialize lock reclamation/acquisition across local processes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if _lexists(path) and _is_reparse(path):
        raise PlaygroundError(f"guard lock playground è un collegamento non ammesso: {path}")
    deadline = clock() + timeout
    key = os.path.normcase(os.path.abspath(path))
    with _THREAD_GUARDS_LOCK:
        local = _THREAD_GUARDS.setdefault(key, threading.Lock())
    remaining = max(0.0, deadline - clock())
    if not local.acquire(timeout=remaining):
        raise PlaygroundError(f"guard lock playground occupato nello stesso processo: {path}")
    try:
        if os.name == "nt":
            fd, info = _open_guard_windows(path)
            initial = os.fstat(fd)
            if info.nNumberOfLinks != 1 or initial.st_nlink != 1:
                os.close(fd)
                raise PlaygroundError(f"guard lock playground è un hard link: {path}")
        else:
            flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(path, flags, 0o600)
            initial = os.fstat(fd)
        try:
            if initial.st_nlink != 1:
                raise PlaygroundError(f"guard lock playground è un hard link: {path}")
            if initial.st_size == 0:
                os.write(fd, b"\0")
            if os.fstat(fd).st_nlink != 1:
                raise PlaygroundError(f"guard lock playground è diventato un hard link: {path}")
            if os.name == "nt":
                import msvcrt

                while True:
                    os.lseek(fd, 0, os.SEEK_SET)
                    try:
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                        break
                    except OSError:
                        if clock() >= deadline:
                            raise PlaygroundError(f"guard lock playground occupato: {path}") from None
                        time.sleep(poll)
                try:
                    if os.fstat(fd).st_nlink != 1:
                        raise PlaygroundError(f"guard lock playground è un hard link: {path}")
                    yield
                finally:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                while True:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        if clock() >= deadline:
                            raise PlaygroundError(f"guard lock playground occupato: {path}") from None
                        time.sleep(poll)
                try:
                    if os.fstat(fd).st_nlink != 1:
                        raise PlaygroundError(f"guard lock playground è un hard link: {path}")
                    yield
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
    finally:
        local.release()


def acquire_lock(
    home: Path | str,
    *,
    timeout: float = LOCK_TIMEOUT,
    stale: float = LOCK_STALE,
    alive: Callable[[int], bool | None] = process_alive_known,
    clock: Callable[[], float] = time.monotonic,
) -> LockHandle:
    p = paths(home)
    deadline = clock() + timeout
    while True:
        token = uuid.uuid4().hex
        payload = {"pid": os.getpid(), "token": token, "created_at": time.time(), "home": os.fspath(p.home)}
        remaining = max(0.0, deadline - clock())
        try:
            with _guard_lock(p.guard, timeout=remaining):
                try:
                    p.lock.mkdir()
                except FileExistsError:
                    if _is_reparse(p.lock):
                        raise PlaygroundError(f"lock playground è un collegamento non ammesso: {p.lock}")
                    data = _read_lock(p.lock)
                    pid = data.get("pid") if data else None
                    valid_pid = isinstance(pid, int) and not isinstance(pid, bool) and pid > 0
                    valid_home = bool(
                        data
                        and isinstance(data.get("home"), str)
                        and canonical_spelling(data["home"])
                        and same_path(data["home"], p.home)
                    )
                    valid_token = bool(data and isinstance(data.get("token"), str) and data.get("token"))
                    try:
                        age = time.time() - p.lock.stat().st_mtime
                    except OSError:
                        age = None
                    owner_alive = alive(pid) if valid_pid and valid_home and valid_token else None
                    removable = valid_pid and owner_alive is False
                    removable = bool(removable or (data is None and age is not None and age > stale))
                    if removable:
                        _remove_any(p.lock)
                        try:
                            p.lock.mkdir()
                        except FileExistsError:
                            raise PlaygroundError(f"lock playground non acquisibile dopo recovery: {p.lock}") from None
                    else:
                        if clock() >= deadline:
                            raise PlaygroundError(f"operazione playground già in corso: {p.lock}")
                        time.sleep(LOCK_POLL)
                        continue
                try:
                    atomic_write_text(p.lock / "state.json", json.dumps(payload, ensure_ascii=False) + "\n")
                    return LockHandle(p.lock, p.guard, token, os.getpid())
                except BaseException:
                    shutil.rmtree(p.lock, ignore_errors=True)
                    raise
        except PlaygroundError as error:
            if "guard lock" not in str(error):
                raise
            if clock() >= deadline:
                raise
            time.sleep(LOCK_POLL)


@contextmanager
def playground_lock(home: Path | str, **kwargs) -> Iterator[LockHandle]:
    handle = acquire_lock(home, **kwargs)
    try:
        yield handle
    finally:
        handle.release()


def assert_owned_process(
    record: Mapping,
    home: Path | str,
    allowed_root: Path | str,
    *,
    process_exe: Callable[[int], str | None] = qdrant_ctl._process_exe,
    process_start: Callable[[int], float | None] = process_started,
    process_working_dir: Callable[[int], Path | None] | None = None,
) -> tuple[int, Path]:
    """Validate a PID record before any stop operation."""
    if not isinstance(record, Mapping):
        raise PlaygroundError("record di processo non valido")
    pid = record.get("pid")
    exe = record.get("exe")
    started = record.get("started")
    cwd_value = record.get("cwd")
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        raise PlaygroundError("record di processo: pid non valido")
    if not isinstance(exe, str) or not exe:
        raise PlaygroundError("record di processo: eseguibile mancante")
    if not isinstance(started, str) or not started:
        raise PlaygroundError("record di processo: started mancante")
    if not isinstance(cwd_value, str) or not canonical_spelling(cwd_value):
        raise PlaygroundError("record di processo: cwd assoluta e canonica richiesta")
    expected_cwd = Path(cwd_value)
    confined(home, expected_cwd, label="cwd del processo")
    if (
        not isinstance(record.get("home"), str)
        or not canonical_spelling(record["home"])
        or not Path(record["home"]).is_absolute()
        or not same_path(record["home"], canonical(home))
    ):
        raise PlaygroundError("record di processo: home non corrisponde al playground")
    expected_raw = Path(exe)
    if not expected_raw.is_absolute():
        raise PlaygroundError("record di processo: eseguibile deve essere assoluto")
    if not canonical_spelling(expected_raw):
        raise PlaygroundError("record di processo: eseguibile deve essere canonico")
    expected_raw = Path(os.path.abspath(expected_raw))
    if not same_path(expected_raw, canonical(expected_raw)):
        raise PlaygroundError("record di processo: eseguibile non è canonico")
    allowed = canonical(allowed_root)
    try:
        expected_raw.relative_to(canonical(home))
    except ValueError:
        if not same_path(expected_raw, allowed):
            raise PlaygroundError(f"record di processo fuori da {allowed_root}: {exe}")
    else:
        confined(home, expected_raw, label="eseguibile del processo")
        try:
            expected_raw.relative_to(allowed)
        except ValueError:
            raise PlaygroundError(f"record di processo fuori da {allowed_root}: {exe}") from None
    running = process_exe(pid)
    if running is None or not qdrant_ctl._same_exe(running, exe):
        raise PlaygroundError(f"pid {pid} non appartiene all'eseguibile registrato")
    try:
        expected_started = datetime.fromisoformat(started)
    except ValueError:
        raise PlaygroundError("record di processo: started non è una data ISO") from None
    if expected_started.tzinfo is None:
        raise PlaygroundError("record di processo: started deve avere il fuso orario")
    actual_started = process_start(pid)
    if actual_started is None:
        raise PlaygroundError(f"pid {pid}: istante di avvio non verificabile")
    if abs(actual_started - expected_started.timestamp()) > PROCESS_START_TOLERANCE:
        raise PlaygroundError(f"pid {pid}: istante di avvio diverso dal record")
    actual_cwd = process_cwd(pid) if process_working_dir is None else process_working_dir(pid)
    if actual_cwd is None:
        raise PlaygroundError(f"pid {pid}: cwd non verificabile")
    if not same_path(actual_cwd, expected_cwd):
        raise PlaygroundError(f"pid {pid}: cwd diversa dal record")
    return pid, expected_raw


def read_process_record(path: Path | str) -> dict:
    target = Path(path)
    if _is_reparse(target):
        raise PlaygroundError(f"record di processo collegato non ammesso: {target}")
    try:
        data = json.loads(target.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise PlaygroundError(f"record di processo mancante: {target}") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PlaygroundError(f"record di processo non leggibile: {e}") from None
    if not isinstance(data, dict):
        raise PlaygroundError(f"record di processo non valido: {target}")
    return data


def normalize_process_record(
    record: Mapping,
    home: Path | str,
    *,
    kind: str,
    executable: Path | str | None = None,
) -> dict:
    """Adapt persisted Qdrant/dashboard state to the strict process-identity record."""
    if kind not in {"qdrant", "dashboard"}:
        raise PlaygroundError(f"tipo di processo non valido: {kind}")
    root = canonical(home)
    if not isinstance(record, Mapping):
        raise PlaygroundError("record persistente di processo non valido")
    pid = record.get("pid")
    if kind == "qdrant":
        exe = record.get("exe")
        started = record.get("started")
        cwd = root / "qdrant"
    else:
        if executable is None:
            raise PlaygroundError("record dashboard: eseguibile atteso")
        exe = os.fspath(executable)
        started = record.get("started")
        cwd = root
        if started is None:
            raise PlaygroundError("record dashboard: process start effettivo mancante")
    return {
        "pid": pid,
        "exe": exe,
        "home": os.fspath(root),
        "started": started,
        "cwd": os.fspath(cwd),
    }


def process_cwd(pid: int) -> Path | None:
    """Actual process cwd when the operating system exposes it."""
    if os.name == "nt":
        return _process_cwd_windows(pid)
    try:
        return canonical(Path(f"/proc/{pid}/cwd"))
    except PlaygroundError:
        return None


def require_free_port(
    port: int,
    *,
    probe: Callable[[int], bool] = qdrant_ctl.port_free,
) -> None:
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise PlaygroundError(f"porta non valida: {port}")
    if not probe(port):
        raise PlaygroundError(f"porta {port} occupata da un processo estraneo")
