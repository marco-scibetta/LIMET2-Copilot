"""Control of the native Qdrant started by the plugin (CD-07; BUG-35; RSK-11).

Standard library only (``setup.py`` imports it before any virtual environment exists).

Rules:

* The plugin only ever stops a process that it started: ``qdrant/qdrant.pid`` holds
  ``{pid, exe, started}`` and a process is "ours" only if the pid exists and its
  executable is the recorded one.
* A port held by anything else is ``estraneo``: ``start`` fails and never kills or
  reuses that process, even if it answers ``/readyz``.
* With ``managed: no`` only the reachability of the external URL is checked.
* Requests to Qdrant never go through a proxy: ``HTTP_PROXY`` has no effect here.
* Variables ``QDRANT__*`` are removed from the child environment: in Qdrant they
  override the generated configuration file (ST-03).

Command line used to start Qdrant (``--config-path``, checked on the Qdrant
v1.20.4 sources, ``src/main.rs``)::

    <binary> --config-path <qdrant/config.yaml>
"""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence
from urllib.parse import urlparse

from limet2.fsutil import atomic_write_text

ATTIVO = "attivo"
FERMO = "fermo"
ESTRANEO = "estraneo"

START_TIMEOUT = 30.0
STOP_TIMEOUT = 10.0
_POLL = 0.2
_HTTP_TIMEOUT = 2.0
_PID_FILE = "qdrant.pid"
_LOG_NAME = "qdrant.log"
_ENV_PREFIX = "QDRANT__"


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


class QdrantCtlError(Exception):
    """Qdrant cannot be started, stopped or inspected."""


@dataclass(frozen=True)
class QdrantStatus:
    state: str  # ATTIVO, FERMO or ESTRANEO
    url: str
    pid: int | None = None
    version: str | None = None
    ready: bool = False
    detail: str = ""


@dataclass(frozen=True)
class _Record:
    pid: int
    exe: str
    started: str


# --- small helpers -------------------------------------------------------------


def _port_of(url: str) -> int:
    parsed = urlparse(url)
    try:
        port = parsed.port
    except ValueError:
        port = None
    if port is None:
        if not parsed.hostname:
            raise QdrantCtlError(f"URL di Qdrant non valido: {url!r}")
        port = 443 if parsed.scheme == "https" else 80
    return port


def _http_get(url: str) -> tuple[int, bytes] | None:
    """Return ``(status, body)``, or None if nothing answers."""
    try:
        with _opener().open(url, timeout=_HTTP_TIMEOUT) as r:
            return r.status, r.read(65536)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (OSError, ValueError, ConnectionError):
        return None
    except Exception:  # http.client errors on a non-HTTP listener
        return None


def _ready(url: str) -> bool:
    answer = _http_get(url.rstrip("/") + "/readyz")
    return answer is not None and answer[0] == 200


def _version(url: str) -> str | None:
    answer = _http_get(url.rstrip("/") + "/")
    if answer is None or answer[0] != 200:
        return None
    try:
        value = json.loads(answer[1]).get("version")
    except (ValueError, AttributeError):
        return None
    return value if isinstance(value, str) else None


def port_free(port: int, host: str = "127.0.0.1") -> bool:
    """True if nothing holds ``port``: the test bind must succeed and nothing may accept a connection.

    On Windows a bind on 127.0.0.1 can succeed even if another process listens
    on 0.0.0.0, so a connection attempt is made too. On POSIX the probe sets
    SO_REUSEADDR, so connections left in TIME_WAIT by a stopped server do not
    make the port look busy; a real listener still makes the bind fail. On
    Windows the option would allow stealing a bound port, so it is not set there.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        if probe.connect_ex((host, port)) == 0:
            return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def build_command(binary: Path, config: Path) -> list[str]:
    return [str(binary), "--config-path", str(config)]


def _child_env(env: dict[str, str] | None) -> dict[str, str]:
    base = dict(os.environ if env is None else env)
    return {k: v for k, v in base.items() if not k.upper().startswith(_ENV_PREFIX)}


# --- process identity ----------------------------------------------------------


def _process_exe_windows(pid: int) -> str | None:
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:  # STILL_ACTIVE
            return None
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not k32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return None
        return buffer.value
    finally:
        k32.CloseHandle(handle)


def _process_exe_posix(pid: int) -> str | None:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        pass
    proc = Path(f"/proc/{pid}/exe")
    if proc.parent.exists():  # Linux
        try:
            return os.readlink(proc).removesuffix(" (deleted)")
        except OSError:
            return None
    try:  # other POSIX systems
        out = subprocess.run(["ps", "-p", str(pid), "-o", "comm="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    name = out.stdout.strip()
    return name if out.returncode == 0 and name else None


def _process_exe(pid: int) -> str | None:
    """Executable path of a running process, or None if it does not run or cannot be read."""
    if not isinstance(pid, int) or pid <= 0:
        return None
    return _process_exe_windows(pid) if os.name == "nt" else _process_exe_posix(pid)


def _process_started_windows(pid: int) -> float | None:
    import ctypes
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
    handle = k32.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        created, exited, kernel, user = (
            wintypes.FILETIME(),
            wintypes.FILETIME(),
            wintypes.FILETIME(),
            wintypes.FILETIME(),
        )
        if not k32.GetProcessTimes(
            handle,
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel),
            ctypes.byref(user),
        ):
            return None
        ticks = (created.dwHighDateTime << 32) | created.dwLowDateTime
        return ticks / 10_000_000 - 11_644_473_600
    finally:
        k32.CloseHandle(handle)


def _process_started_posix(pid: int) -> float | None:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
        fields = stat[stat.rfind(")") + 2 :].split()
        start_ticks = int(fields[19])
        uptime = float(Path("/proc/uptime").read_text(encoding="ascii").split()[0])
        hz = int(os.sysconf("SC_CLK_TCK"))
        return time.time() - uptime + start_ticks / hz
    except (OSError, ValueError, IndexError, AttributeError):
        return None


def process_started(pid: int) -> float | None:
    """Unix timestamp at which a PID was created, or None when unknown."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    return (
        _process_started_windows(pid)
        if os.name == "nt"
        else _process_started_posix(pid)
    )


def _proc_state(pid: int) -> str | None:
    """Linux process state from /proc, or None when the information is unavailable."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
        tail = text.rsplit(")", 1)[1].lstrip()
        return tail[0] if tail else None
    except (OSError, UnicodeError, IndexError):
        return None


def process_alive(pid: int) -> bool:
    """True if a process with this pid runs (used for stale lock detection)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    if os.name == "nt":
        return _process_exe_windows(pid) is not None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return _proc_state(pid) not in {"Z", "X"}


def _same_exe(a: str, b: str) -> bool:
    def norm(p: str) -> str:
        return os.path.normcase(os.path.realpath(p))

    return norm(a) == norm(b)


def _is_ours(rec: _Record) -> bool:
    running = _process_exe(rec.pid)
    return running is not None and _same_exe(running, rec.exe)


# --- pid file ------------------------------------------------------------------


def _pid_path(qdir: Path) -> Path:
    return Path(qdir) / _PID_FILE


def _read_record(qdir: Path) -> _Record | None:
    try:
        data = json.loads(_pid_path(qdir).read_text(encoding="utf-8"))
        pid, exe, started = data["pid"], data["exe"], data["started"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(pid, int) or isinstance(pid, bool) or not isinstance(exe, str) or not isinstance(started, str):
        return None
    return _Record(pid, exe, started)


def _write_record(qdir: Path, rec: _Record) -> None:
    text = json.dumps({"pid": rec.pid, "exe": rec.exe, "started": rec.started}, ensure_ascii=False, indent=2) + "\n"
    atomic_write_text(_pid_path(qdir), text)


def _remove_record(qdir: Path) -> None:
    _pid_path(qdir).unlink(missing_ok=True)


# --- public API ----------------------------------------------------------------


def status(qdir: Path, url: str, managed: bool = True) -> QdrantStatus:
    """Report ``attivo``, ``fermo`` or ``estraneo``. Never writes anything.

    ``attivo``: our process runs (``ready`` tells whether ``/readyz`` answers), or,
    with ``managed=False``, the external URL answers ``/readyz``.
    ``estraneo``: the port is held by something that is not our process.
    ``fermo``: nothing answers.
    """
    if not managed:
        if _ready(url):
            return QdrantStatus(ATTIVO, url, version=_version(url), ready=True, detail="URL esterno raggiungibile")
        return QdrantStatus(FERMO, url, detail="URL esterno non raggiungibile")

    rec = _read_record(qdir)
    if rec is not None and _is_ours(rec):
        ready = _ready(url)
        return QdrantStatus(ATTIVO, url, pid=rec.pid, version=_version(url) if ready else None, ready=ready)
    port = _port_of(url)
    if not port_free(port):
        return QdrantStatus(ESTRANEO, url, detail=f"porta {port} occupata da un processo estraneo")
    return QdrantStatus(FERMO, url)


def _log_tail(path: Path, lines: int = 8) -> str:
    try:
        return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


def start(
    qdir: Path,
    binary: Path,
    config: Path,
    url: str,
    *,
    args: Sequence[str] | None = None,
    log_path: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: float = START_TIMEOUT,
) -> QdrantStatus:
    """Start Qdrant if it is not already running and wait for ``/readyz``.

    ``args`` replaces the default arguments (``--config-path <config>``); tests use it
    to run a stand-in server. Raises ``QdrantCtlError`` if the port belongs to
    another process: that process is neither stopped nor reused.
    """
    qdir, binary, config = Path(qdir), Path(binary), Path(config)
    current = status(qdir, url, managed=True)
    if current.state == ESTRANEO:
        raise QdrantCtlError(
            f"porta {_port_of(url)} occupata da un processo estraneo: non lo termino né lo riuso. "
            "Libera la porta o scegline un'altra (--qdrant-port)"
        )
    if current.state == ATTIVO:
        return current if current.ready else _wait_ready(qdir, url, current.pid, timeout, None)

    if not binary.is_file():
        raise QdrantCtlError(f"binario di Qdrant non trovato: {binary}")
    if args is None and not config.is_file():
        raise QdrantCtlError(f"configurazione di Qdrant non trovata: {config}")
    if args is None:
        command = build_command(binary, config)
    else:
        command = [str(binary), *args]

    log_path = Path(log_path) if log_path is not None else qdir.parent / "logs" / _LOG_NAME
    log_path.parent.mkdir(parents=True, exist_ok=True)
    kwargs: dict = {"cwd": str(qdir), "env": _child_env(env), "stdin": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    with open(log_path, "ab") as log:
        try:
            proc = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, **kwargs)
        except OSError as e:
            raise QdrantCtlError(f"avvio di Qdrant non riuscito: {type(e).__name__}: {e}") from None
    started = process_started(proc.pid)
    if started is None:
        stop_error = None
        if proc.poll() is None:
            try:
                _terminate(proc.pid, force=True)
                proc.wait(5)
            except (OSError, subprocess.SubprocessError):
                stop_error = "e non è stato possibile fermarlo"
        suffix = f" {stop_error}" if stop_error else ""
        raise QdrantCtlError(
            f"Qdrant pid {proc.pid}: istante di avvio non verificabile{suffix}"
        )
    _write_record(
        qdir,
        _Record(
            proc.pid,
            str(binary.resolve()),
            datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds"),
        ),
    )
    return _wait_ready(qdir, url, proc.pid, timeout, proc, log_path)


def _wait_ready(
    qdir: Path,
    url: str,
    pid: int | None,
    timeout: float,
    proc: subprocess.Popen | None,
    log_path: Path | None = None,
) -> QdrantStatus:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            _remove_record(qdir)
            tail = _log_tail(log_path) if log_path else ""
            raise QdrantCtlError(f"Qdrant si è fermato subito (codice {proc.returncode}). Ultime righe del log:\n{tail}")
        if _ready(url):
            return status(qdir, url, managed=True)
        time.sleep(_POLL)
    if proc is not None:
        stop(qdir, timeout=STOP_TIMEOUT)
    raise QdrantCtlError(f"Qdrant non risponde a /readyz entro {timeout:g} secondi: {url}")


def _wait_gone(pid: int, exe: str, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        running = _process_exe(pid)
        if running is None or not _same_exe(running, exe):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)


def _terminate(pid: int, force: bool) -> bool:
    """Ask (or force) the process to end. Return False if the request itself failed."""
    if os.name == "nt":
        cmd = ["taskkill", "/PID", str(pid), "/T"] + (["/F"] if force else [])
        try:
            return subprocess.run(cmd, capture_output=True, timeout=15).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    return True


def stop(qdir: Path, timeout: float = STOP_TIMEOUT) -> bool:
    """Stop our Qdrant. Return True if a process of ours was stopped.

    A process is ended only if its pid and its executable are the recorded ones. A
    record that points to a dead process, or to a pid now used by something else,
    is just removed.
    """
    rec = _read_record(qdir)
    if rec is None:
        return False
    if not _is_ours(rec):
        _remove_record(qdir)
        return False
    if _terminate(rec.pid, force=False) and _wait_gone(rec.pid, rec.exe, timeout):
        _remove_record(qdir)
        return True
    if _is_ours(rec):  # re-check: never force a pid that is no longer ours
        _terminate(rec.pid, force=True)
        if not _wait_gone(rec.pid, rec.exe, timeout):
            raise QdrantCtlError(f"Qdrant (pid {rec.pid}) non si ferma")
    _remove_record(qdir)
    return True
