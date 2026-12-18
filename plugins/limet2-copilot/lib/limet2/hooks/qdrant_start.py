"""Qdrant start from ``sessionStart`` (HK-09, DH-05).

The hook never waits for Qdrant: it launches a detached child (``python -m
limet2.hooks.qdrant_start``) that calls ``qdrant.ensure_running`` and writes the
start log. The child outlives the session (probe T31). Nothing here may raise.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

from limet2 import home as home_mod
from limet2 import hookio

EVENT = "qdrant-start"
LOG_NAME = "qdrant-start.log"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")

# subprocess.* creation flags exist only on Windows, so the values are spelled out
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000


def _lib_dir() -> Path:
    return Path(__file__).resolve().parents[2]


def _command() -> list[str]:
    return [sys.executable, "-m", "limet2.hooks.qdrant_start"]


def detach_kwargs(nt: bool) -> dict[str, Any]:
    """``Popen`` options that let the child survive the hook (HK-09.4)."""
    if nt:
        return {"creationflags": DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW}
    return {"start_new_session": True}


def _is_local(url: str) -> bool:
    try:
        return (urlparse(url).hostname or "") in LOCAL_HOSTS
    except ValueError:
        return False


def wants_start(config: Mapping[str, Any]) -> bool:
    """HK-09.1/09.3: managed instance on the local URL. ``autostart`` is ignored (Q-H1 = b)."""
    if not bool(config.get("infra.qdrant.managed", True)):
        return False
    url = str(config.get("infra.qdrant.url") or "")
    return not url or _is_local(url)  # no URL means the default one, which is local


def spawn(home: Path) -> subprocess.Popen:
    import subprocess

    env = dict(os.environ)
    env["LIMET2_HOME"] = str(home)
    lib = str(_lib_dir())
    env["PYTHONPATH"] = lib + os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else lib
    return subprocess.Popen(
        _command(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        env=env,
        **detach_kwargs(os.name == "nt"),
    )


def on_session_start(inp: hookio.HookInput, home: Path) -> dict | None:
    """Launch the detached starter when needed; contributes no context."""
    started = time.monotonic()
    outcome = "error"
    try:
        from limet2 import config

        if not wants_start(config.load(home)):
            outcome = "skipped"
        else:
            spawn(home)
            outcome = "spawned"
    except Exception:  # noqa: BLE001
        outcome = "error"
    hookio.log(f"{EVENT}-hook", outcome, started, home)
    return None


def _write_detail(home: Path, text: str) -> None:
    try:
        folder = home / "logs"
        folder.mkdir(exist_ok=True)
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        (folder / LOG_NAME).write_text(f"{stamp} {text}\n", encoding="utf-8")
    except OSError:
        return


def run(home: Path, ensure: Callable[..., None] | None = None) -> str:
    """Child side: make Qdrant answer and log the result. Returns ``ok``, ``skipped`` or ``error``."""
    started = time.monotonic()
    try:
        from limet2 import config

        if ensure is None:
            from limet2 import qdrant

            ensure = qdrant.ensure_running

        values = config.load(home)
        if not wants_start(values):
            outcome, detail = "skipped", "nessuna azione: istanza non gestita dal plugin"
        else:
            ensure(home, values)
            outcome, detail = "ok", "Qdrant risponde"
    except Exception as e:  # noqa: BLE001 - includes QdrantError (foreign process, not installed, timeout)
        first = (str(e).splitlines() or [""])[0]
        outcome, detail = "error", f"{type(e).__name__}: {first}"
    _write_detail(home, f"{outcome} {detail}")
    hookio.log(EVENT, outcome, started, home)
    return outcome


def main() -> int:
    try:
        run(home_mod.resolve())
    except BaseException:  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
