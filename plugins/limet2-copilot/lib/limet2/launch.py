"""Start, reuse and stop the local dashboard process (DB-01).

``dashboard`` starts uvicorn of the plugin environment as a detached process on 127.0.0.1, keeps
port, token, pid and start time in ``cache/dashboard.json`` (owner-only) and prints the URL with the
token in the fragment. A second call reuses the running instance. ``dashboard --stop`` ends it.
"""

from __future__ import annotations

import dataclasses
import json
import os
import secrets as token_source
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from limet2 import config as config_mod
from limet2 import home as home_mod
from limet2 import jobs, launcher, qdrant
from limet2.fsutil import atomic_write_text
from limet2.qdrant_ctl import process_alive
from limet2.secrets import SecretError, _restrict_to_owner

EXIT_OK, EXIT_ERROR, EXIT_USAGE = 0, 1, 2
STATE_NAME = "dashboard.json"
LOG_NAME = "dashboard.log"
APP = "limet2.dashboard.app:factory"
ENV_TOKEN = "LIMET2_DASHBOARD_TOKEN"
ENV_PORT = "LIMET2_DASHBOARD_PORT"
HEALTH_WAIT = 20.0
POLL = 0.2
DEFAULT_PORT = 8787


class LaunchError(Exception):
    """A failure with the three parts every dashboard error has: what, why, how to fix it."""

    def __init__(self, errore: str, causa: str, rimedio: str) -> None:
        super().__init__(f"{errore}: {causa}")
        self.errore, self.causa, self.rimedio = errore, causa, rimedio


def probe(port: int, timeout: float = 1.0) -> dict[str, Any] | None:
    """The answer of ``GET /api/health`` of a dashboard on ``port``, else None."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None
    return data if isinstance(data, dict) and data.get("ok") is True and "versione" in data else None


def port_busy(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def _spawn(argv: Sequence[str], env: Mapping[str, str], log: Path) -> int:
    """Detached process: it outlives this command. The arguments are a list, never a shell string."""
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        # Not DETACHED_PROCESS: the venv python.exe relaunches the base interpreter, which would open a console of its own.
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    else:
        kwargs["start_new_session"] = True
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as out:
        return subprocess.Popen(list(argv), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=dict(env), **kwargs).pid


@dataclasses.dataclass
class Edges:
    """Everything that touches the machine, so tests need no real process."""

    spawn: Callable[[Sequence[str], Mapping[str, str], Path], int] = _spawn
    probe: Callable[[int], dict[str, Any] | None] = probe
    alive: Callable[[int], bool] = process_alive
    port_busy: Callable[[int], bool] = port_busy
    terminate: Callable[[int], None] = jobs._terminate_tree
    ensure_qdrant: Callable[..., None] = qdrant.ensure_running
    browser: Callable[[str], Any] = webbrowser.open
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic


def state_path(home: Path) -> Path:
    return home_mod.paths(home).cache / STATE_NAME


def read_state(home: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(state_path(home).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ok = (
        isinstance(data, dict)
        and isinstance(data.get("port"), int) and not isinstance(data.get("port"), bool)
        and isinstance(data.get("pid"), int) and not isinstance(data.get("pid"), bool)
        and isinstance(data.get("token"), str) and data["token"]
    )
    return data if ok else None


def _write_state(home: Path, state: Mapping[str, Any]) -> None:
    path = state_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        atomic_write_text(path, json.dumps(state, indent=2) + "\n", prepare=_restrict_to_owner)
    except SecretError as e:
        raise LaunchError("Stato della dashboard non salvato", str(e), "Controlla i permessi della cartella cache") from None


def _clear_state(home: Path) -> None:
    state_path(home).unlink(missing_ok=True)


def url_of(state: Mapping[str, Any]) -> str:
    return f"http://127.0.0.1:{state['port']}/#t={state['token']}"


def running(home: Path, edges: Edges) -> dict[str, Any] | None:
    """The state of the live dashboard: the pid is alive and ``health`` answers on its port."""
    state = read_state(home)
    if state and edges.alive(state["pid"]) and edges.probe(state["port"]):
        return state
    return None


def _warnings_qdrant(home: Path, values: Mapping[str, Any], edges: Edges) -> list[str]:
    """Start the plugin's own Qdrant when it is managed; never anything else (BUG-35). A failure is a warning."""
    if not values.get("infra.qdrant.managed", True):
        return []
    try:
        edges.ensure_qdrant(home, values)
    except qdrant.QdrantError as e:
        return [f"Qdrant del plugin non avviato: {e}"]
    return []


def start(home: Path, env: Mapping[str, str], edges: Edges | None = None, python: str | None = None) -> tuple[dict[str, Any], bool, list[str]]:
    """``(state, reused, warnings)``. Raises ``LaunchError``."""
    edges = edges or Edges()
    live = running(home, edges)
    if live:
        return live, True, []
    _clear_state(home)
    values = config_mod.load(home).values
    port = int(values.get("general.dashboard.port", DEFAULT_PORT))
    if edges.port_busy(port):
        raise LaunchError(
            f"La porta {port} è occupata", "Un altro programma la sta usando",
            "Cambia general.dashboard.port nelle impostazioni (nessuna porta alternativa viene scelta)",
        )
    warnings = _warnings_qdrant(home, values, edges)
    try:
        jobs.JobStore(home).reconcile()
    except jobs.JobError:
        pass
    token = token_source.token_urlsafe(32)
    argv = [python or sys.executable, "-m", "uvicorn", APP, "--factory", "--host", "127.0.0.1", "--port", str(port)]
    child_env = dict(env, **{ENV_TOKEN: token, ENV_PORT: str(port)})
    log = home_mod.paths(home).logs / LOG_NAME
    try:
        pid = edges.spawn(argv, child_env, log)
    except OSError as e:
        raise LaunchError("Dashboard non avviata", f"{type(e).__name__}: {e}", "Controlla l'ambiente del plugin con /limet2-copilot:limet-doctor") from None
    deadline = edges.clock() + HEALTH_WAIT
    while not edges.probe(port):
        if not edges.alive(pid) or edges.clock() >= deadline:
            if edges.alive(pid):
                edges.terminate(pid)
            raise LaunchError("Dashboard non avviata", "il processo non risponde a /api/health", f"Leggi {log}")
        edges.sleep(POLL)
    state = {"port": port, "token": token, "pid": pid, "avvio": datetime.now().astimezone().isoformat(timespec="seconds")}
    _write_state(home, state)
    return state, False, warnings


def stop(home: Path, edges: Edges | None = None) -> str:
    """``"fermata"``, ``"nessuna"`` or ``"non_verificata"`` (a live pid that does not answer is never killed)."""
    edges = edges or Edges()
    state = read_state(home)
    if state is None:
        _clear_state(home)
        return "nessuna"
    if not edges.alive(state["pid"]):
        _clear_state(home)
        return "nessuna"
    if not edges.probe(state["port"]):
        _clear_state(home)
        return "non_verificata"
    edges.terminate(state["pid"])
    _clear_state(home)
    return "fermata"


def _fail(e: LaunchError) -> int:
    print(f"{e.errore}\nCausa: {e.causa}\nRimedio: {e.rimedio}", file=sys.stderr)
    return EXIT_ERROR


def main(args: Sequence[str], cwd: Path | None = None, edges: Edges | None = None, environ: Mapping[str, str] | None = None) -> int:
    unknown = [a for a in args if a != "--stop"]
    if unknown:
        print(f"dashboard: opzione sconosciuta {unknown[0]}", file=sys.stderr)
        return EXIT_USAGE
    edges = edges or Edges()
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        print(f"{launcher.PREFIX} {e}", file=sys.stderr)
        return EXIT_USAGE
    if "--stop" in args:
        result = stop(home, edges)
        print({
            "fermata": "Dashboard fermata.",
            "nessuna": "Nessuna dashboard attiva.",
            "non_verificata": "Il processo registrato non risponde come dashboard: non è stato terminato; il file di stato è stato rimosso.",
        }[result])
        return EXIT_OK
    env = launcher.build_env(os.environ if environ is None else environ, home_mod.PLUGIN_DIR)
    try:
        state, reused, warnings = start(home, env, edges)
    except LaunchError as e:
        return _fail(e)
    for warning in warnings:
        print(f"Attenzione: {warning}", file=sys.stderr)
    url = url_of(state)
    print(("Dashboard già attiva: " if reused else "Dashboard avviata: ") + url)
    if config_mod.load(home).values.get("general.dashboard.open_browser", True):
        try:
            edges.browser(url)
        except Exception:
            pass
    return EXIT_OK
