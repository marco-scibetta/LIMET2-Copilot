"""Isolated playground lifecycle, state, path and process guards.

The CLI delegates to these standard-library-first primitives so init, reset and
remove remain independently testable and fail closed without the playground venv.
"""

from __future__ import annotations

import argparse
import contextvars
import ctypes
import hashlib
import json
import os
import re
import select
import signal
import shutil
import subprocess
import sys
import threading
import time
import uuid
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
RESET_MARKER_NAME = ".limet2-copilot-playground.resetting.json"
SCHEMA_VERSION = 1
QDRANT_PORT = 6434
DASHBOARD_PORT = 8788
MANIFEST_STATES = frozenset({"initializing", "ready", "resetting", "removing"})
SESSION_ENV = "L2C_PG_GENERATION"
SESSION_ID_ENV = "L2C_PG_ID"
REMOVE_PHASES = ("prepared", "deleting", "finalized")
LOCK_TIMEOUT = 2.0
LOCK_POLL = 0.02
LOCK_STALE = 30.0
PROCESS_START_TOLERANCE = 1.1
_MOUNT_INFO = Path("/proc/self/mountinfo")
_THREAD_GUARDS: dict[str, threading.Lock] = {}
_THREAD_GUARDS_LOCK = threading.Lock()
_SERVICE_LOCKS: contextvars.ContextVar[frozenset[str]] = contextvars.ContextVar(
    "playground_service_locks",
    default=frozenset(),
)

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TOP_KEYS = frozenset(
    {
        "schema_version",
        "id",
        "state",
        "phase",
        "generation",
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


def _open_windows_process(pid: int, *, terminate: bool = False):
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    access = (
        0x0400  # PROCESS_QUERY_INFORMATION
        | 0x0010  # PROCESS_VM_READ
        | 0x00100000  # SYNCHRONIZE
        | (0x0001 if terminate else 0)  # PROCESS_TERMINATE
    )
    return k32.OpenProcess(access, False, pid)


def _process_started_handle_windows(process) -> float | None:
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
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


def _process_started_windows(pid: int) -> float | None:
    from ctypes import wintypes

    process = _open_windows_process(pid)
    if not process:
        return None
    try:
        return _process_started_handle_windows(process)
    finally:
        ctypes.WinDLL("kernel32").CloseHandle(process)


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


def _process_cwd_handle_windows(process) -> Path | None:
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
    except PermissionError:
        return None


def _process_cwd_windows(pid: int) -> Path | None:
    process = _open_windows_process(pid)
    if not process:
        return None
    try:
        return _process_cwd_handle_windows(process)
    finally:
        ctypes.WinDLL("kernel32").CloseHandle(process)


def _process_exe_handle_windows(process) -> str | None:
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    size = wintypes.DWORD(32768)
    buffer = ctypes.create_unicode_buffer(size.value)
    if not k32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
        return None
    return buffer.value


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
    base = canonical(base_raw)
    target = canonical(raw)
    lexical_base: Path | None = None
    for parent in (base_raw, base):
        try:
            raw.relative_to(parent)
        except ValueError:
            continue
        lexical_base = parent
        break
    if lexical_base is None:
        raise PlaygroundError(f"{label} fuori dalla home playground: {candidate}") from None
    try:
        target.relative_to(base)
    except ValueError:
        raise PlaygroundError(f"{label} risolve fuori dalla home playground: {candidate}") from None
    current = raw
    while True:
        if current.exists() and _is_reparse(current):
            raise PlaygroundError(f"{label} attraversa un collegamento: {current}")
        if current == lexical_base:
            break
        try:
            current = current.parent
        except OSError:
            raise PlaygroundError(f"{label} non verificabile: {candidate}") from None
        if current == current.parent and current != lexical_base:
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
    reset_marker: Path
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
        reset_marker=root.parent / RESET_MARKER_NAME,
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
    generation: int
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
            "generation": self.generation,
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
        generation=1,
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
        generation = data["generation"]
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
    if type(generation) is not int or generation < 1:
        raise PlaygroundError("manifest: generation non valida")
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
        generation=generation,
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
    generation = manifest.generation + 1 if manifest.state == "resetting" and state == "ready" else manifest.generation
    return replace(manifest, state=state, phase=phase, generation=generation)


def read_manifest_candidate(home: Path | str) -> dict:
    """Read raw manifest data for a service gate without trusting lifecycle paths."""
    p = paths(home)
    if _is_reparse(p.manifest):
        raise PlaygroundError("playground.json è un collegamento non ammesso")
    try:
        data = json.loads(p.manifest.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PlaygroundError(f"manifest playground non leggibile: {e}") from None
    if not isinstance(data, dict):
        raise PlaygroundError("manifest playground: la radice deve essere un oggetto")
    return data


def is_playground_home(home: Path | str) -> bool:
    """Return whether lifecycle metadata claims ``home`` as a playground."""
    p = paths(home)
    return any(
        _lexists(path)
        for path in (p.manifest, p.remove_marker, p.reset_marker)
    )


def _manifest_from_file(home: Path | str) -> Manifest | None:
    p = paths(home)
    if not _lexists(p.manifest):
        return None
    raw = read_manifest_candidate(home)
    main_raw = raw.get("main_home")
    if not isinstance(main_raw, str) or not Path(main_raw).is_absolute():
        raise PlaygroundError("manifest playground: main_home mancante o non valido")
    return parse_manifest(raw, home, main_raw)


def _managed_manifest(home: Path | str) -> Manifest | None:
    p = paths(home)
    if _lexists(p.remove_marker) or _lexists(p.reset_marker):
        raise PlaygroundError("playground in manutenzione/rimozione: operazione di servizio non ammessa")
    return _manifest_from_file(home)


def _expected_runtime_config(manifest: Manifest) -> dict:
    return {
        "general.playground": True,
        "general.dashboard.port": manifest.dashboard_port,
        "infra.qdrant.managed": True,
        "infra.qdrant.port": manifest.qdrant_port,
        "infra.qdrant.url": manifest.qdrant_url,
    }


def _assert_runtime_config(manifest: Manifest, values: Mapping) -> None:
    expected = _expected_runtime_config(manifest)
    invalid = [
        key
        for key, required in expected.items()
        if type(values.get(key)) is not type(required) or values.get(key) != required
    ]
    if invalid:
        raise PlaygroundError(
            "configurazione playground protetta non valida: "
            + ", ".join(sorted(invalid))
        )


def validate_playground_config(
    home: Path | str,
    values: Mapping,
    *,
    allow_initializing: bool = False,
) -> Manifest | None:
    """Validate manifest-owned config without permitting an unready service."""
    manifest = _managed_manifest(home)
    if manifest is None:
        return None
    if manifest.state == "initializing" and allow_initializing:
        return manifest
    if manifest.state != "ready":
        raise PlaygroundError(f"playground {manifest.state}: configurazione non disponibile")
    _assert_runtime_config(manifest, values)
    return manifest


def validate_playground_config_write(home: Path | str, values: Mapping) -> Manifest | None:
    """Reject a persistent write that changes values owned by a playground manifest."""
    p = paths(home)
    if _lexists(p.remove_marker):
        raise PlaygroundError("rimozione playground in corso: configurazione non modificabile")
    manifest = _manifest_from_file(home)
    if manifest is None or manifest.state == "initializing":
        return manifest
    _assert_runtime_config(manifest, values)
    return manifest


def require_service_session(home: Path | str, environ: Mapping[str, str] | None = None) -> None:
    """Block service starters outside the exact ready playground incarnation."""
    env = os.environ if environ is None else environ
    session_supplied = SESSION_ENV in env or SESSION_ID_ENV in env
    manifest = _managed_manifest(home)
    if manifest is None:
        if session_supplied:
            raise PlaygroundError(
                "sessione playground obsoleta: il playground non esiste; riesegui il launcher corrente"
            )
        return
    if manifest.state != "ready":
        raise PlaygroundError(f"playground {manifest.state}: i servizi non possono partire")
    generation = env.get(SESSION_ENV, "")
    incarnation = env.get(SESSION_ID_ENV, "")
    if generation != str(manifest.generation) or incarnation != manifest.id:
        raise PlaygroundError(
            "sessione playground non autorizzata: avvia Copilot con il launcher generato dal playground"
        )


@contextmanager
def service_guard(
    home: Path | str,
    environ: Mapping[str, str] | None = None,
    *,
    timeout: float = 30.0,
):
    """Serialize a playground service start with reset/remove."""
    require_service_session(home, environ)
    if not is_playground_home(home):
        yield
        return
    lock_key = os.path.normcase(os.path.abspath(os.fspath(home)))
    held = _SERVICE_LOCKS.get()
    if lock_key in held:
        yield
        return
    with playground_lock(home, timeout=timeout):
        require_service_session(home, environ)
        token = _SERVICE_LOCKS.set(held | {lock_key})
        try:
            yield
        finally:
            _SERVICE_LOCKS.reset(token)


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


class ProcessLease:
    """Stable OS token for one verified process."""

    def __init__(self, pid: int, exe: Path, cwd: Path, started: str, token, *, windows: bool):
        self.pid = pid
        self.exe = exe
        self.cwd = cwd
        self.started = started
        self.token = token
        self.windows = windows
        self.closed = False

    def terminate(self, signal_number: int = signal.SIGTERM) -> bool:
        if self.closed:
            raise PlaygroundError("process lease già chiuso")
        if self.windows:
            from ctypes import wintypes

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
            kernel.TerminateProcess.restype = wintypes.BOOL
            return bool(kernel.TerminateProcess(self.token, 1))
        if not hasattr(signal, "pidfd_send_signal"):
            raise PlaygroundError("pidfd signal non disponibile su questo sistema")
        try:
            signal.pidfd_send_signal(self.token, signal_number)
            return True
        except ProcessLookupError:
            return False

    def wait(self, timeout: float = 15.0) -> bool:
        if self.closed:
            return True
        if self.windows:
            from ctypes import wintypes

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            kernel.WaitForSingleObject.restype = wintypes.DWORD
            return kernel.WaitForSingleObject(self.token, max(0, int(timeout * 1000))) == 0
        poller = select.poll()
        poller.register(self.token, select.POLLIN)
        return bool(poller.poll(max(0, int(timeout * 1000))))

    def close(self) -> None:
        if self.closed:
            return
        if self.windows:
            ctypes.WinDLL("kernel32").CloseHandle(self.token)
        else:
            os.close(self.token)
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()


def acquire_process_lease(
    record: Mapping,
    home: Path | str,
    allowed_root: Path | str,
    *,
    process_exe: Callable[[int], str | None] = qdrant_ctl._process_exe,
    process_start: Callable[[int], float | None] = process_started,
    process_working_dir: Callable[[int], Path | None] | None = None,
) -> ProcessLease:
    """Open a stable pidfd/handle and bind it to the already-validated record."""
    pid, exe = assert_owned_process(
        record,
        home,
        allowed_root,
        process_exe=process_exe,
        process_start=process_start,
        process_working_dir=process_working_dir,
    )
    cwd = Path(record["cwd"])
    started = str(record["started"])
    if os.name == "nt":
        handle = _open_windows_process(pid, terminate=True)
        if not handle:
            raise PlaygroundError(f"pid {pid}: handle di processo non acquisibile")
        try:
            assert_owned_process(
                record,
                home,
                allowed_root,
                process_exe=lambda _pid: _process_exe_handle_windows(handle),
                process_start=lambda _pid: _process_started_handle_windows(handle),
                process_working_dir=lambda _pid: _process_cwd_handle_windows(handle),
            )
        except BaseException:
            ctypes.WinDLL("kernel32").CloseHandle(handle)
            raise
        return ProcessLease(pid, exe, cwd, started, handle, windows=True)
    if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
        raise PlaygroundError("pidfd non disponibile: terminazione stabile non possibile")
    try:
        pidfd = os.pidfd_open(pid)
    except OSError as e:
        raise PlaygroundError(f"pid {pid}: pidfd non acquisibile: {e}") from None
    try:
        assert_owned_process(
            record,
            home,
            allowed_root,
            process_exe=process_exe,
            process_start=process_start,
            process_working_dir=process_working_dir,
        )
    except BaseException:
        os.close(pidfd)
        raise
    return ProcessLease(pid, exe, cwd, started, pidfd, windows=False)


@dataclass(frozen=True)
class SetupRun:
    returncode: int
    pid: int | None = None


@dataclass(frozen=True)
class LifecycleOptions:
    confirm_model_download: bool = False
    confirmed_remove: bool = False


@dataclass(frozen=True)
class ResetMarker:
    schema_version: int
    phase: str
    manifest_id: str
    target: Path
    entries: tuple[tuple[Path, Path], ...]

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "phase": self.phase,
            "manifest_id": self.manifest_id,
            "target": os.fspath(self.target),
            "entries": [
                {"source": os.fspath(source), "quarantine": os.fspath(quarantine)}
                for source, quarantine in self.entries
            ],
        }


RESET_PHASES = ("quarantine", "deleting", "rebuilding", "ready")
SETUP_RECORD_NAME = "playground-setup.json"
SAMPLE_NAMES = ("pg-shop", "pg-lib")


def _plugin_version(plugin_dir: Path) -> str:
    try:
        value = json.loads((Path(plugin_dir) / "plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError) as e:
        raise PlaygroundError(f"plugin.json non leggibile: {e}") from None
    if not isinstance(value, str) or not value:
        raise PlaygroundError("plugin.json: versione non valida")
    return value


def sanitized_environment(base: Mapping[str, str], home: Path | str) -> dict[str, str]:
    """Remove every LIMET2 override, then set the one home the child may use."""
    env = {
        key: value
        for key, value in base.items()
        if not key.startswith(("LIMET2_", "L2C_PG_"))
    }
    env["LIMET2_HOME"] = str(Path(home))
    return env


def _runtime_setup_path(home: Path | str) -> Path:
    return Path(home) / "cache" / SETUP_RECORD_NAME


def _validate_persistent_state(home: Path) -> None:
    for relative in (
        "config.yaml",
        "projects.json",
        "secrets.yaml",
        "setup.lock",
        "backups",
        "qdrant",
        "qdrant/config.yaml",
    ):
        path = home / relative
        if not _lexists(path):
            continue
        if _is_reparse(path):
            raise PlaygroundError(f"stato playground collegato non ammesso: {path}")
        if path.is_file() and path.stat().st_nlink != 1:
            raise PlaygroundError(f"stato playground con hard link non ammesso: {path}")
        if path.is_dir() and _crosses_mount(home, path):
            raise PlaygroundError(f"stato playground attraverso un mount: {path}")


def _write_setup_record(home: Path, pid: int, cwd: Path) -> None:
    started = process_started(pid)
    if started is None:
        raise PlaygroundError(f"processo setup {pid}: istante di avvio non verificabile")
    exe = qdrant_ctl._process_exe(pid)
    if not exe:
        raise PlaygroundError(f"processo setup {pid}: eseguibile non verificabile")
    record = {
        "pid": pid,
        "exe": exe,
        "home": str(home),
        "started": datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds"),
        "cwd": str(Path(cwd).resolve()),
    }
    path = _runtime_setup_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(record, indent=2) + "\n")


def _write_setup_spawning_record(home: Path) -> None:
    path = _runtime_setup_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "phase": "spawning",
        "owner_pid": os.getpid(),
        "home": str(canonical(home)),
        "started": now_iso(),
    }
    atomic_write_text(path, json.dumps(record, indent=2) + "\n")


def register_setup_process(home: Path) -> None:
    """Replace the pre-spawn sentinel with the setup process owned identity."""
    _write_setup_record(home, os.getpid(), Path.cwd())


def release_setup_process(home: Path, pid: int) -> None:
    path = _runtime_setup_path(home)
    if not path.exists():
        return
    record = read_process_record(path)
    current_pid = record.get("pid")
    if current_pid == pid:
        path.unlink(missing_ok=True)


def _check_setup_record(home: Path) -> None:
    path = _runtime_setup_path(home)
    if path.exists():
        record = read_process_record(path)
        if record.get("phase") == "spawning":
            owner_pid = record.get("owner_pid")
            if (
                not isinstance(owner_pid, int)
                or isinstance(owner_pid, bool)
                or owner_pid <= 0
            ):
                raise PlaygroundError(f"{path}: pid launcher setup non valido")
            alive = process_alive_known(owner_pid)
            if alive is None:
                raise PlaygroundError(
                    f"launcher setup {owner_pid}: stato non verificabile"
                )
            if alive:
                raise PlaygroundError(
                    f"setup playground in avvio dal pid {owner_pid}"
                )
            raise PlaygroundError(
                "setup playground figlio senza identità dopo la morte del launcher: "
                "non è sicuro continuare"
            )
        pid = record.get("pid")
        if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
            raise PlaygroundError(f"{path}: pid setup non valido")
        alive = process_alive_known(pid)
        if alive is None:
            raise PlaygroundError(f"processo setup {pid}: stato non verificabile")
        if alive is True:
            assert_owned_process(record, home, Path(record["exe"]))
            raise PlaygroundError(f"setup playground ancora in corso (pid {pid})")
        path.unlink(missing_ok=True)

    setup_lock = Path(home) / "setup.lock"
    if not _lexists(setup_lock):
        return
    if _is_reparse(setup_lock):
        raise PlaygroundError(f"setup.lock è un collegamento non ammesso: {setup_lock}")
    try:
        data = json.loads(setup_lock.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PlaygroundError(f"setup.lock non leggibile: {e}") from None
    if not isinstance(data, dict):
        raise PlaygroundError("setup.lock non valido")
    pid = data.get("pid")
    started = data.get("started")
    if (
        not isinstance(pid, int)
        or isinstance(pid, bool)
        or pid <= 0
        or not isinstance(started, str)
        or not started
    ):
        raise PlaygroundError("setup.lock: pid o started non valido")
    alive = process_alive_known(pid)
    if alive is None:
        raise PlaygroundError(f"processo setup {pid}: stato non verificabile")
    if alive is False:
        setup_lock.unlink(missing_ok=True)
        return
    executable = qdrant_ctl._process_exe(pid)
    cwd = process_cwd(pid)
    if not executable or cwd is None:
        raise PlaygroundError(f"processo setup {pid}: identità non verificabile")
    record = {
        "pid": pid,
        "exe": executable,
        "home": str(canonical(home)),
        "started": started,
        "cwd": str(cwd),
    }
    assert_owned_process(record, home, Path(executable))
    raise PlaygroundError(f"setup playground ancora in corso tramite setup.lock (pid {pid})")


def _default_setup_command(plugin_dir: Path, confirm_model: bool) -> list[str]:
    command = [
        "uv",
        "run",
        "--no-project",
        "--no-config",
        "--managed-python",
        "--python",
        "3.12",
        str(Path(plugin_dir) / "scripts" / "setup.py"),
        "--qdrant-port",
        str(QDRANT_PORT),
    ]
    if confirm_model:
        command.append("--confirm-model-download")
    return command


def _run_setup_child(
    command: Sequence[str],
    env: Mapping[str, str],
    cwd: Path,
    home: Path,
    on_spawn: Callable[[int], None] | None = None,
) -> SetupRun:
    _write_setup_spawning_record(home)
    try:
        child_env = dict(env)
        child_env["L2C_PG_SETUP"] = "1"
        proc = subprocess.Popen(
            list(command),
            cwd=cwd,
            env=child_env,
            stdin=None,
            stdout=None,
            stderr=None,
        )
        try:
            _write_setup_record(home, proc.pid, cwd)
            if on_spawn is not None:
                on_spawn(proc.pid)
            code = proc.wait()
        except BaseException:
            if proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            raise
    finally:
        _runtime_setup_path(home).unlink(missing_ok=True)
    return SetupRun(code, proc.pid)


def _sample_hashes(sample_root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in SAMPLE_NAMES:
        folder = Path(sample_root) / name
        if not folder.is_dir() or _is_reparse(folder):
            raise PlaygroundError(f"progetto d'esempio mancante o non valido: {folder}")
        assert_tree_safe(folder)
        digest = hashlib.sha256()
        found = False
        for path in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
            if path.is_dir():
                continue
            relative = path.relative_to(folder).as_posix().encode("utf-8")
            digest.update(len(relative).to_bytes(4, "big"))
            digest.update(relative)
            digest.update(path.read_bytes())
            found = True
        if not found:
            raise PlaygroundError(f"progetto d'esempio vuoto: {folder}")
        result[name] = digest.hexdigest()
    return result


def assert_tree_safe(root: Path, *, label: str = "albero") -> None:
    """Fail before deletion/copy if a tree contains reparse, mount or hard-link entries."""
    root = Path(root)
    if not _lexists(root):
        return
    if _is_reparse(root):
        raise PlaygroundError(f"{label}: collegamento non ammesso: {root}")
    if root.is_file():
        if root.stat().st_nlink != 1:
            raise PlaygroundError(f"{label}: hard link non ammesso: {root}")
        return
    if not root.is_dir():
        raise PlaygroundError(f"{label}: tipo file non ammesso: {root}")
    stack = [root]
    while stack:
        folder = stack.pop()
        if _crosses_mount(root.parent, folder):
            raise PlaygroundError(f"{label}: mount non ammesso: {folder}")
        try:
            entries = list(folder.iterdir())
        except OSError as e:
            raise PlaygroundError(f"{label}: cartella non leggibile: {e}") from None
        for item in entries:
            if _is_reparse(item):
                raise PlaygroundError(f"{label}: collegamento non ammesso: {item}")
            if item.is_dir():
                stack.append(item)
            elif item.is_file():
                try:
                    if item.stat().st_nlink != 1:
                        raise PlaygroundError(f"{label}: hard link non ammesso: {item}")
                except OSError as e:
                    raise PlaygroundError(f"{label}: file non verificabile: {e}") from None
            else:
                raise PlaygroundError(f"{label}: tipo file non ammesso: {item}")


def assert_deletion_tree_safe(root: Path) -> None:
    """Preflight recursive deletion: never follow links, but allow unlinking leaf links/files."""
    root = Path(root)
    if not _lexists(root):
        return
    if _is_reparse(root) or not root.is_dir():
        raise PlaygroundError(f"rimozione: root non è una cartella canonica: {root}")
    stack = [root]
    while stack:
        folder = stack.pop()
        if _crosses_mount(root.parent, folder):
            raise PlaygroundError(f"rimozione: mount non ammesso: {folder}")
        try:
            entries = list(folder.iterdir())
        except OSError as e:
            raise PlaygroundError(f"rimozione: cartella non leggibile: {e}") from None
        for item in entries:
            if _is_reparse(item):
                continue
            if item.is_dir():
                stack.append(item)
            elif not item.is_file():
                raise PlaygroundError(f"rimozione: tipo file non ammesso: {item}")


def safe_quarantine(source: Path, quarantine: Path, home: Path) -> None:
    confined(home, source, label="origine reset")
    confined(home, quarantine, label="quarantena reset")
    if not _lexists(source) or _lexists(quarantine):
        return
    assert_tree_safe(source)
    quarantine.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, quarantine)
    assert_tree_safe(quarantine)


def safe_delete_path(path: Path, base: Path) -> None:
    target = Path(path)
    if not _lexists(target):
        return
    base_path = Path(base)
    try:
        target.relative_to(base_path)
    except ValueError:
        raise PlaygroundError(f"cancellazione fuori dall'ambito ammesso: {target}") from None
    assert_tree_safe(target, label="cancellazione")
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()


def _playground_config_values() -> dict:
    from limet2 import config

    values = config.defaults()
    values.update(
        {
            "general.playground": True,
            "general.dashboard.port": DASHBOARD_PORT,
            "infra.qdrant.managed": True,
            "infra.qdrant.port": QDRANT_PORT,
            "infra.qdrant.url": f"http://127.0.0.1:{QDRANT_PORT}",
        }
    )
    return values


def _playground_qdrant_config(home: Path) -> str:
    import json as json_mod

    p = Path(home)
    qdir = p / "qdrant"
    storage = json_mod.dumps(str(qdir / "storage"), ensure_ascii=False)
    snapshots = json_mod.dumps(str(qdir / "snapshots"), ensure_ascii=False)
    return (
        "# Generated by LIMET2-Copilot playground. Do not edit: reset rewrites it.\n"
        "service:\n"
        "  host: 127.0.0.1\n"
        f"  http_port: {QDRANT_PORT}\n"
        "  grpc_port: null\n"
        "  enable_cors: false\n"
        "storage:\n"
        f"  storage_path: {storage}\n"
        f"  snapshots_path: {snapshots}\n"
        "telemetry_disabled: true\n"
    )


def _write_playground_qdrant_config(home: Path) -> None:
    qdir = Path(home) / "qdrant"
    qdir.mkdir(parents=True, exist_ok=True)
    text = _playground_qdrant_config(home)
    atomic_write_text(qdir / "config.yaml", text)


def validate_playground_service_config(home: Path | str, values: Mapping) -> Manifest | None:
    """Validate app and native Qdrant configuration before a playground contact."""
    manifest = validate_playground_config(home, values)
    if manifest is None:
        return None
    config_path = manifest.home / "qdrant" / "config.yaml"
    confined(manifest.home, config_path, label="config Qdrant playground")
    if _is_reparse(config_path):
        raise PlaygroundError("config Qdrant playground è un collegamento non ammesso")
    try:
        actual = config_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise PlaygroundError(f"config Qdrant playground non leggibile: {e}") from None
    if actual != _playground_qdrant_config(manifest.home):
        raise PlaygroundError(
            "config Qdrant playground alterata: esegui playground reset"
        )
    return manifest


def _apply_playground_config(home: Path) -> None:
    from limet2 import config

    _validate_persistent_state(home)
    config.save(home, _playground_config_values())
    _write_playground_qdrant_config(home)
    effective = config.file_values(home)
    expected = {
        "general.playground": True,
        "general.dashboard.port": DASHBOARD_PORT,
        "infra.qdrant.managed": True,
        "infra.qdrant.port": QDRANT_PORT,
        "infra.qdrant.url": f"http://127.0.0.1:{QDRANT_PORT}",
    }
    if any(effective.get(key) != value for key, value in expected.items()):
        raise PlaygroundError("configurazione playground non corrisponde ai valori isolati attesi")
    backups = config.list_backups(home)
    for backup in backups:
        backup.unlink(missing_ok=True)


def _copy_samples(home: Path, sample_root: Path, *, replace: bool = True) -> None:
    workspace = home / "workspace"
    if replace:
        safe_delete_path(workspace, home) if _lexists(workspace) else None
    workspace.mkdir(parents=True, exist_ok=True)
    for name in SAMPLE_NAMES:
        source = Path(sample_root) / name
        target = workspace / name
        if not source.is_dir() or _is_reparse(source):
            raise PlaygroundError(f"progetto d'esempio non valido: {source}")
        assert_tree_safe(source)
        shutil.copytree(source, target)


def _write_sample_registry(home: Path) -> None:
    from limet2 import registry

    registry_path = home / "projects.json"
    if _lexists(registry_path):
        if _is_reparse(registry_path) or (registry_path.is_file() and registry_path.stat().st_nlink != 1):
            raise PlaygroundError(f"projects.json playground non è un file regolare confinato: {registry_path}")
        registry_path.unlink()
    registry.save(home, {})
    entries = (
        ("pg-lib", "PG Lib", []),
        ("pg-shop", "PG Shop", ["pg_lib"]),
    )
    for folder, name, linked in entries:
        root = home / "workspace" / folder
        registry.add(
            home,
            {
                "name": name,
                "root": str(root),
                "docs": ["docs"],
                "linked": linked,
                "vcs": {"enabled": False},
            },
        )
    actual = registry.load(home)
    if set(actual) != {"pg_lib", "pg_shop"}:
        raise PlaygroundError("registry playground non contiene esattamente pg_shop e pg_lib")
    expected = {
        "pg_lib": (home / "workspace" / "pg-lib", []),
        "pg_shop": (home / "workspace" / "pg-shop", ["pg_lib"]),
    }
    for slug, entry in actual.items():
        root = Path(entry["root"])
        if root.parent != home / "workspace":
            raise PlaygroundError("registry playground: root fuori da workspace")
        expected_root, linked = expected[slug]
        if root != expected_root:
            raise PlaygroundError(f"registry playground: root inattesa per {slug}")
        if entry.get("docs") != ["docs"] or entry.get("linked") != linked:
            raise PlaygroundError(f"registry playground: docs o collegamenti inattesi per {slug}")
        if entry.get("vcs", {}).get("enabled") is not False:
            raise PlaygroundError(f"registry playground: VCS deve essere spento per {slug}")


def _shell_quote(value: Path | str) -> str:
    return "'" + str(value).replace("'", "'\"'\"'") + "'"


def _powershell_quote(value: Path | str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def write_session_launchers(home: Path, manifest: Manifest) -> None:
    shop = home / "workspace" / "pg-shop"
    ps = "\n".join(
        [
            "$ErrorActionPreference = 'Stop'",
            "Get-ChildItem Env: | Where-Object { $_.Name -Like 'LIMET2_*' -or $_.Name -Like 'L2C_PG_*' } | ForEach-Object { Remove-Item $_.PSPath }",
            f"$env:LIMET2_HOME = {_powershell_quote(home)}",
            f"$env:L2C_PG_GENERATION = '{manifest.generation}'",
            f"$env:L2C_PG_ID = '{manifest.id}'",
            f"& copilot -C {_powershell_quote(shop)}",
            "",
        ]
    )
    sh = "\n".join(
        [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            "for prefix in LIMET2_ L2C_PG_; do while IFS= read -r name; do unset \"$name\"; done < <(compgen -v \"$prefix\"); done",
            f"export LIMET2_HOME={_shell_quote(home)}",
            f"export L2C_PG_GENERATION='{manifest.generation}'",
            f"export L2C_PG_ID='{manifest.id}'",
            f"exec copilot -C {_shell_quote(shop)}",
            "",
        ]
    )
    home.mkdir(parents=True, exist_ok=True)
    atomic_write_text(home / "start-playground.ps1", ps)
    atomic_write_text(home / "start-playground.sh", sh)
    if os.name != "nt":
        (home / "start-playground.sh").chmod(0o700)


def _reset_roots(manifest: Manifest) -> tuple[Path, ...]:
    return (
        manifest.home / "workspace",
        manifest.home / "config.yaml",
        manifest.home / "projects.json",
        manifest.home / "secrets.yaml",
        manifest.home / "cache",
        manifest.home / "jobs",
        manifest.home / "backups",
        manifest.home / "assets",
        manifest.home / "qdrant" / "storage",
        manifest.home / "qdrant" / "snapshots",
    )


def _new_reset_marker(manifest: Manifest) -> ResetMarker:
    ident = uuid.uuid4().hex
    roots = _reset_roots(manifest)
    entries = tuple(
        (
            root,
            root.parent / f".limet-reset-{ident}-{index}-{root.name}",
        )
        for index, root in enumerate(roots)
    )
    return ResetMarker(SCHEMA_VERSION, "quarantine", manifest.id, manifest.home, entries)


def _parse_reset_marker(data: object, manifest: Manifest) -> ResetMarker:
    if not isinstance(data, dict) or set(data) != {
        "schema_version",
        "phase",
        "manifest_id",
        "target",
        "entries",
    }:
        raise PlaygroundError("marker reset non valido")
    if type(data["schema_version"]) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise PlaygroundError("marker reset: schema_version non valida")
    if data["phase"] not in RESET_PHASES or data["manifest_id"] != manifest.id:
        raise PlaygroundError("marker reset: fase o manifest non validi")
    if not isinstance(data["target"], str) or not canonical_spelling(data["target"]) or not same_path(data["target"], manifest.home):
        raise PlaygroundError("marker reset: target non valido")
    entries = data["entries"]
    if not isinstance(entries, list) or len(entries) != 10:
        raise PlaygroundError("marker reset: elenco voci non valido")
    parsed: list[tuple[Path, Path]] = []
    for item in entries:
        if not isinstance(item, dict) or set(item) != {"source", "quarantine"}:
            raise PlaygroundError("marker reset: voce non valida")
        source, quarantine = item["source"], item["quarantine"]
        if (
            not isinstance(source, str)
            or not isinstance(quarantine, str)
            or not canonical_spelling(source)
            or not canonical_spelling(quarantine)
        ):
            raise PlaygroundError("marker reset: percorsi non canonici")
        source_path, quarantine_path = Path(source), Path(quarantine)
        confined(manifest.home, source_path, label="origine reset")
        confined(manifest.home, quarantine_path, label="quarantena reset")
        parsed.append((source_path, quarantine_path))
    expected_sources = set(_reset_roots(manifest))
    if {source for source, _ in parsed} != expected_sources:
        raise PlaygroundError("marker reset: origini non corrispondono al baseline")
    for source, quarantine in parsed:
        if quarantine.parent != source.parent or not quarantine.name.startswith(".limet-reset-"):
            raise PlaygroundError("marker reset: quarantena fuori dalla sua origine")
    if len({quarantine for _, quarantine in parsed}) != len(parsed):
        raise PlaygroundError("marker reset: quarantene duplicate")
    return ResetMarker(
        SCHEMA_VERSION,
        data["phase"],
        manifest.id,
        manifest.home,
        tuple(parsed),
    )


def save_reset_marker(home: Path, marker: ResetMarker, manifest: Manifest) -> None:
    checked = _parse_reset_marker(marker.to_dict(), manifest)
    p = paths(home)
    atomic_write_text(p.reset_marker, json.dumps(checked.to_dict(), indent=2) + "\n")


def load_reset_marker(home: Path, manifest: Manifest) -> ResetMarker | None:
    p = paths(home)
    if _is_reparse(p.reset_marker):
        raise PlaygroundError("marker reset è un collegamento non ammesso")
    if not p.reset_marker.exists():
        return None
    try:
        data = json.loads(p.reset_marker.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise PlaygroundError(f"marker reset non leggibile: {e}") from None
    return _parse_reset_marker(data, manifest)


def _require_no_reset_marker(home: Path) -> None:
    if paths(home).reset_marker.exists():
        raise PlaygroundError("un reset playground è incompleto: riprendi il reset prima dell'operazione")


def _require_manifest_target(
    home: Path,
    main_home: Path,
    *,
    sample_hashes: Mapping[str, str],
    plugin_version: str,
) -> Manifest:
    target = validate_target(home, main_home)
    p = paths(target)
    if p.reset_marker.exists():
        raise PlaygroundError("reset playground incompleto: completa o rimuovi il playground")
    marker = load_remove_marker(target)
    if marker is not None:
        raise PlaygroundError("rimozione playground in corso: non avviare un'altra operazione")
    if p.manifest.exists():
        manifest = load_manifest(target, main_home)
        if manifest.plugin_version != plugin_version:
            raise PlaygroundError(
                f"versione playground {manifest.plugin_version} diversa dal plugin {plugin_version}"
            )
        if dict(manifest.sample_hashes) != dict(sample_hashes):
            raise PlaygroundError("i progetti d'esempio sono cambiati: usa reset/remove e ricrea il playground")
        return manifest
    if target.exists() and any(target.iterdir()):
        raise PlaygroundError(
            f"la cartella {target} esiste ma non ha un playground.json valido: non è stato cancellato nulla"
        )
    manifest = new_manifest(target, main_home, plugin_version, sample_hashes)
    save_manifest(target, manifest, main_home)
    return manifest


def _restore_baseline(home: Path, sample_root: Path, manifest: Manifest) -> None:
    _apply_playground_config(home)
    _copy_samples(home, sample_root)
    _write_sample_registry(home)
    hashes = _sample_hashes(sample_root)
    if dict(manifest.sample_hashes) != hashes:
        raise PlaygroundError("hash dei progetti d'esempio diverso dal baseline")
    write_session_launchers(home, manifest)


def _port_is_listening(port: int) -> bool:
    if os.name == "nt":
        try:
            result = subprocess.run(
                ["netstat", "-ano", "-p", "tcp"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as e:
            raise PlaygroundError(f"impossibile verificare la porta {port}: {e}") from None
        if result.returncode != 0:
            raise PlaygroundError(f"netstat fallito durante la verifica della porta {port}")
        for line in result.stdout.splitlines():
            fields = line.split()
            if len(fields) < 5 or fields[-2] != "LISTENING":
                continue
            local = fields[1].rsplit(":", 1)
            if len(local) == 2 and local[1].isdigit() and int(local[1]) == port:
                return True
        return False
    tables = (Path("/proc/net/tcp"), Path("/proc/net/tcp6"))
    checked = False
    for table in tables:
        if not table.is_file():
            continue
        checked = True
        try:
            lines = table.read_text(encoding="ascii").splitlines()[1:]
        except OSError as e:
            raise PlaygroundError(f"impossibile leggere {table}: {e}") from None
        for line in lines:
            fields = line.split()
            if len(fields) < 4 or fields[3] != "0A":
                continue
            local = fields[1].rsplit(":", 1)
            if len(local) == 2 and int(local[1], 16) == port:
                return True
    if not checked:
        raise PlaygroundError("impossibile verificare le porte senza /proc/net/tcp")
    return False


def require_ports_unbound(*ports: int) -> None:
    listeners = [port for port in ports if _port_is_listening(port)]
    if listeners:
        joined = ", ".join(str(port) for port in listeners)
        raise PlaygroundError(f"porte del playground ancora occupate: {joined}")


def _finish_init(
    home: Path,
    main_home: Path,
    manifest: Manifest,
    sample_root: Path,
) -> Manifest:
    _restore_baseline(home, sample_root, manifest)
    ready = transition_manifest(manifest, "ready", "ready")
    save_manifest(home, ready, main_home)
    return ready


def init_playground(
    main_home: Path | str,
    plugin_dir: Path | str,
    sample_root: Path | str,
    *,
    target: Path | str | None = None,
    confirm_model_download: bool = False,
    environ: Mapping[str, str] | None = None,
    setup_runner: Callable[
        [Sequence[str], Mapping[str, str], Path, Path], SetupRun
    ] = _run_setup_child,
) -> Manifest:
    """Create/resume the isolated home and leave every service stopped."""
    main = canonical(main_home)
    plugin = canonical(plugin_dir)
    home = validate_target(default_home() if target is None else target, main)
    samples = Path(sample_root)
    hashes = _sample_hashes(samples)
    version = _plugin_version(plugin)
    env = sanitized_environment(dict(os.environ if environ is None else environ), home)
    with playground_lock(home):
        manifest = _require_manifest_target(
            home,
            main,
            sample_hashes=hashes,
            plugin_version=version,
        )
        if manifest.state == "ready":
            return manifest
        if manifest.state != "initializing":
            raise PlaygroundError(f"playground non inizializzabile nello stato {manifest.state}")
        _validate_persistent_state(home)
        _check_setup_record(home)
        stop_playground_services(home, manifest)
        require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
        manifest = replace(manifest, phase="setup")
        save_manifest(home, manifest, main)
        command = _default_setup_command(plugin, confirm_model_download)
        try:
            result = setup_runner(command, env, home, home)
            returncode = result.returncode if isinstance(result, SetupRun) else int(result)
            if returncode != 0:
                raise PlaygroundError(f"setup playground fallito (codice {returncode})")
            try:
                stop_playground_services(home, manifest)
            except PlaygroundError as e:
                raise PlaygroundError(f"servizi playground non fermati in modo verificabile: {e}") from None
            require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
            ready = _finish_init(home, main, manifest, samples)
            return ready
        except BaseException as e:
            try:
                stop_playground_services(home, manifest)
                require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
            except PlaygroundError as stop_error:
                raise PlaygroundError(
                    f"{e}; inoltre i servizi non sono stati fermati in modo verificabile: {stop_error}"
                ) from e
            raise


def _quarantine_reset(home: Path, manifest: Manifest, marker: ResetMarker) -> ResetMarker:
    for source, quarantine in marker.entries:
        if _lexists(source) and _lexists(quarantine):
            raise PlaygroundError(f"reset inconsistente: origine e quarantena presenti: {source}")
        if _lexists(source):
            safe_quarantine(source, quarantine, home)
    return replace(marker, phase="deleting")


def _delete_reset_quarantines(marker: ResetMarker) -> ResetMarker:
    for _, quarantine in marker.entries:
        safe_delete_path(quarantine, marker.target)
    return replace(marker, phase="rebuilding")


def _validate_reset_marker_state(marker: ResetMarker) -> None:
    for source, quarantine in marker.entries:
        source_exists = _lexists(source)
        quarantine_exists = _lexists(quarantine)
        if marker.phase == "quarantine":
            if source_exists and quarantine_exists:
                raise PlaygroundError(f"reset inconsistente: origine e quarantena presenti: {source}")
        elif marker.phase == "deleting":
            if source_exists:
                raise PlaygroundError(f"reset inconsistente: origine presente nella fase deleting: {source}")
        elif marker.phase in ("rebuilding", "ready"):
            if quarantine_exists:
                raise PlaygroundError(f"reset inconsistente: quarantena presente nella fase {marker.phase}: {quarantine}")


def reset_playground(
    main_home: Path | str,
    sample_root: Path | str,
    *,
    target: Path | str | None = None,
) -> Manifest:
    """Return the playground to the deterministic init state without opening sockets."""
    main = canonical(main_home)
    home = validate_target(default_home() if target is None else target, main)
    samples = Path(sample_root)
    hashes = _sample_hashes(samples)
    with playground_lock(home):
        marker = load_remove_marker(home)
        if marker is not None:
            raise PlaygroundError("rimozione playground in corso: il reset non può partire")
        _check_setup_record(home)
        manifest = load_manifest(home, main)
        if dict(manifest.sample_hashes) != hashes:
            raise PlaygroundError("i progetti d'esempio non corrispondono al manifest")
        reset_marker = load_reset_marker(home, manifest)
        if reset_marker is None:
            if manifest.state == "ready":
                manifest = transition_manifest(manifest, "resetting", "quarantine")
            elif manifest.state != "resetting":
                raise PlaygroundError(f"reset non ammesso nello stato {manifest.state}")
            save_manifest(home, manifest, main)
            reset_marker = _new_reset_marker(manifest)
            save_reset_marker(home, reset_marker, manifest)
        _validate_reset_marker_state(reset_marker)
        for source, quarantine in reset_marker.entries:
            if _lexists(source):
                assert_tree_safe(source)
            if _lexists(quarantine):
                assert_tree_safe(quarantine)
        stop_playground_services(home, manifest)
        require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
        if reset_marker.phase == "quarantine":
            reset_marker = _quarantine_reset(home, manifest, reset_marker)
            save_reset_marker(home, reset_marker, manifest)
        if reset_marker.phase == "deleting":
            reset_marker = _delete_reset_quarantines(reset_marker)
            save_reset_marker(home, reset_marker, manifest)
        if reset_marker.phase == "rebuilding":
            _restore_baseline(home, samples, manifest)
            reset_marker = replace(reset_marker, phase="ready")
            current = load_manifest(home, main)
            if current.state == "resetting":
                current = transition_manifest(current, "ready", "ready")
                current = replace(current, last_reset_at=now_iso())
                save_manifest(home, current, main)
            write_session_launchers(home, current)
            save_reset_marker(home, reset_marker, manifest)
        if reset_marker.phase == "ready":
            paths(home).reset_marker.unlink(missing_ok=True)
            return load_manifest(home, main)
        raise PlaygroundError(f"fase reset non riconosciuta: {reset_marker.phase}")


def remove_playground(
    home: Path | str,
    main_home: Path | str | None = None,
    *,
    confirmed: bool = False,
) -> bool:
    """Remove only a manifest-owned playground, including recovery from a tombstone."""
    target = Path(home)
    p = paths(target)
    if not confirmed:
        raise PlaygroundError("rimozione playground non confermata")
    with playground_lock(target):
        marker = load_remove_marker(target)
        manifest: Manifest | None = None
        if marker is None:
            if not p.manifest.exists():
                raise PlaygroundError(f"nessun playground valido da rimuovere: {target}")
            raw = read_manifest_candidate(target)
            main = Path(raw.get("main_home", "")) if raw.get("main_home") else Path(main_home or "")
            if not main.is_absolute():
                raise PlaygroundError("manifest playground: main_home non disponibile")
            manifest = load_manifest(target, main)
            if manifest.state != "removing":
                manifest = transition_manifest(manifest, "removing", "prepared")
                save_manifest(target, manifest, manifest.main_home)
            assert_deletion_tree_safe(marker.target if marker is not None else target)
            _check_setup_record(target)
            stop_playground_services(target, manifest)
            require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
            marker = new_remove_marker(manifest)
            save_remove_marker(target, marker)
        action = remove_recovery_action(marker)
        if action == "rename":
            if not _lexists(marker.target):
                raise PlaygroundError("home playground scomparsa prima del rename")
            if marker.tombstone.exists():
                raise PlaygroundError(f"tombstone già presente: {marker.tombstone}")
            if _lexists(marker.target):
                raw = read_manifest_candidate(marker.target)
                main = Path(raw.get("main_home", "")) if raw.get("main_home") else Path()
                if not main.is_absolute():
                    raise PlaygroundError("manifest playground recovery: main_home mancante")
                recovered_manifest = load_manifest(marker.target, main)
                assert_deletion_tree_safe(marker.target)
                stop_playground_services(marker.target, recovered_manifest)
                require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
            os.replace(marker.target, marker.tombstone)
            marker = replace(marker, phase="deleting")
            save_remove_marker(target, marker)
            action = "delete"
        if action == "delete":
            if marker.phase == "prepared":
                raw = read_manifest_candidate(marker.tombstone)
                if raw.get("id") != marker.manifest_id or not same_path(
                    raw.get("home", ""), marker.target
                ):
                    raise PlaygroundError("tombstone non appartiene al marker di rimozione")
                marker = replace(marker, phase="deleting")
                save_remove_marker(target, marker)
            elif marker.phase == "deleting" and _lexists(marker.tombstone / MANIFEST_NAME):
                raw = read_manifest_candidate(marker.tombstone)
                if raw.get("id") != marker.manifest_id:
                    raise PlaygroundError("manifest tombstone non corrisponde al marker")
            require_ports_unbound(QDRANT_PORT, DASHBOARD_PORT)
            if not marker.tombstone.is_dir():
                raise PlaygroundError(f"tombstone non è una cartella: {marker.tombstone}")
            assert_deletion_tree_safe(marker.tombstone)
            shutil.rmtree(marker.tombstone)
            marker = replace(marker, phase="finalized")
            save_remove_marker(target, marker)
            action = "finalize"
        if action != "finalize":
            raise PlaygroundError(f"fase remove non riconosciuta: {action}")
        p.reset_marker.unlink(missing_ok=True)
        p.remove_marker.unlink(missing_ok=True)
        return True


def default_sample_root(plugin_dir: Path) -> Path:
    return Path(plugin_dir) / "playground"


def _stop_record(
    path: Path,
    home: Path,
    *,
    kind: str,
    allowed_root: Path | str,
    timeout: float = 15.0,
) -> bool:
    if not path.exists():
        return False
    raw = read_process_record(path)
    pid = raw.get("pid")
    alive = process_alive_known(pid) if isinstance(pid, int) and not isinstance(pid, bool) else None
    if alive is False:
        path.unlink(missing_ok=True)
        return False
    if alive is None:
        raise PlaygroundError(f"{path}: processo non identificabile")
    normalized = normalize_process_record(raw, home, kind=kind, executable=raw.get("exe") if kind == "dashboard" else None)
    if kind == "dashboard":
        allowed_root = raw.get("exe")
        if not isinstance(allowed_root, str):
            raise PlaygroundError("dashboard: eseguibile mancante")
    with acquire_process_lease(normalized, home, allowed_root) as lease:
        lease.terminate(signal.SIGTERM)
        if not lease.wait(timeout):
            lease.terminate(signal.SIGKILL)
            if not lease.wait(5):
                raise PlaygroundError(f"{kind} pid {lease.pid} non si è fermato")
    path.unlink(missing_ok=True)
    return True


def stop_playground_qdrant(home: Path, manifest: Manifest) -> bool:
    """Stop only the manifest-owned Qdrant using a verified process lease."""
    qdrant_recorded = manifest.qdrant_pid.exists()
    qdrant_stopped = _stop_record(
        manifest.qdrant_pid,
        manifest.home,
        kind="qdrant",
        allowed_root=manifest.home / "qdrant",
    )
    if qdrant_recorded:
        from limet2 import qdrant

        qdrant.invalidate(manifest.qdrant_url)
    return qdrant_stopped


def stop_playground_services(home: Path, manifest: Manifest) -> bool:
    """Stop owned services with stable handles and no HTTP/port probe."""
    qdrant_stopped = stop_playground_qdrant(home, manifest)
    dashboard_stopped = _stop_record(
        manifest.dashboard_state,
        manifest.home,
        kind="dashboard",
        allowed_root=manifest.home,
    )
    return qdrant_stopped or dashboard_stopped


def require_free_port(
    port: int,
    *,
    probe: Callable[[int], bool] = qdrant_ctl.port_free,
) -> None:
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise PlaygroundError(f"porta non valida: {port}")
    if not probe(port):
        raise PlaygroundError(f"porta {port} occupata da un processo estraneo")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        self.exit(2, f"{self.prog}: opzioni non valide: {message}\n")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="limet.py playground")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--confirm-model-download", action="store_true")
    sub.add_parser("reset")
    remove = sub.add_parser("remove")
    remove.add_argument("--yes", action="store_true")
    return parser


def _parse_args(args: Sequence[str]) -> argparse.Namespace:
    try:
        return _parser().parse_args(list(args))
    except SystemExit as e:
        raise PlaygroundError(f"opzioni playground non valide (codice {e.code})") from None


def _resolve_main_home(environ: Mapping[str, str]) -> Path:
    from limet2 import home as home_mod

    target = default_home()
    current = environ.get("LIMET2_HOME")
    if current and same_path(current, target):
        raw = read_manifest_candidate(target)
        main = raw.get("main_home")
        if not isinstance(main, str) or not Path(main).is_absolute():
            raise PlaygroundError("manifest playground: main_home non disponibile")
        load_manifest(target, Path(main))
        return canonical(main)
    if current:
        return canonical(current)
    return canonical(home_mod.resolve())


def _confirm_remove(home: Path, args: argparse.Namespace) -> bool:
    if args.yes:
        return True
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise PlaygroundError(
            "remove richiede una conferma interattiva; usa --yes solo se il consenso è esplicito"
        )
    answer = input(f"Rimuovere il playground {home}? Scrivi RIMUOVI: ")
    return answer.strip() == "RIMUOVI"


def cli_main(args: Sequence[str], cwd: Path | None = None) -> int:
    """Public CLI entry: remove stays stdlib-only; init/reset run in the main venv."""
    from limet2 import home as home_mod, launcher

    try:
        parsed = _parse_args(args)
    except PlaygroundError as e:
        print(str(e), file=sys.stderr)
        return 2
    target = default_home()
    if parsed.command == "remove":
        try:
            if not _confirm_remove(target, parsed):
                print("Rimozione annullata: non è stato cancellato nulla.", file=sys.stderr)
                return 1
            remove_playground(target, confirmed=True)
            print(f"Playground rimosso: {target}")
            return 0
        except PlaygroundError as e:
            print(f"playground remove: {e}", file=sys.stderr)
            return 1
    try:
        main = _resolve_main_home(os.environ)
        python = launcher.venv_python(home_mod.paths(main))
        if not python.is_file():
            raise PlaygroundError(
                f"venv dell'installazione principale mancante: {main}; esegui il setup principale"
            )
        env = sanitized_environment(dict(os.environ), main)
        env = launcher.build_env(env, home_mod.PLUGIN_DIR)
        child = [
            str(python),
            "-m",
            "limet2.playground",
            "--internal",
            parsed.command,
        ]
        if parsed.command == "init" and parsed.confirm_model_download:
            child.append("--confirm-model-download")
        completed = subprocess.run(child, cwd=cwd or Path.cwd(), env=env)
        return int(completed.returncode)
    except (PlaygroundError, launcher.LauncherError, OSError) as e:
        print(f"playground {parsed.command}: {e}", file=sys.stderr)
        return 1


def internal_main(args: Sequence[str]) -> int:
    from limet2 import home as home_mod, jobs

    try:
        parsed = _parse_args(args)
        main = canonical(home_mod.resolve())
        plugin = canonical(home_mod.PLUGIN_DIR)
        samples = default_sample_root(plugin)
        jobs.report_progress("preparing")
        try:
            jobs.claim_playground_mutation()
        except jobs.JobCancellationWon as e:
            print(f"playground: {e}", file=sys.stderr)
            return 1
        if parsed.command == "init":
            jobs.report_progress("mutating")
            init_playground(
                main,
                plugin,
                samples,
                confirm_model_download=bool(parsed.confirm_model_download),
            )
            print(f"Playground inizializzato: {default_home()}")
            return 0
        if parsed.command == "reset":
            jobs.report_progress("mutating")
            reset_playground(main, samples)
            print(f"Playground ripristinato: {default_home()}")
            return 0
        if parsed.command == "remove":
            if not parsed.yes:
                raise PlaygroundError(
                    "remove interno richiede la conferma esplicita --yes"
                )
            jobs.report_progress("mutating")
            remove_playground(default_home(), main, confirmed=True)
            print(f"Playground rimosso: {default_home()}")
            return 0
    except PlaygroundError as e:
        print(f"playground: {e}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    argv = list(sys.argv[1:])
    if argv and argv[0] == "--internal":
        raise SystemExit(internal_main(argv[1:]))
    raise SystemExit(cli_main(argv))
