"""Venv side of the hooks: events the trampoline forwards here (DH-01).

Each handler takes a ``HookInput`` and the LIMET2_HOME path and returns the hook
output object or None. Handlers are added by their tasks (change log, context,
snapshot, Qdrant start). Nothing here may raise or exit non-zero.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Callable

from limet2 import home as home_mod
from limet2 import hookio

Handler = Callable[[hookio.HookInput, Path], "dict | None"]

HANDLERS: dict[str, Handler] = {}


from limet2.hooks import changelog  # noqa: E402 - needs Handler defined above

HANDLERS["postToolUse"] = changelog.on_post_tool_use
HANDLERS["sessionStart"] = changelog.on_session_start


def dispatch(event: str, raw: bytes | None, home: Path) -> dict | None:
    handler = HANDLERS.get(event)
    if handler is None:
        return None
    inp = hookio.parse(raw, event)
    if inp is None:
        return None
    try:
        out = handler(inp, home)
    except Exception:  # noqa: BLE001 - a handler bug must not reach the session
        return None
    return out if isinstance(out, dict) and out else None


def main(argv: list[str], stdin=None, stdout=None) -> int:
    started = time.monotonic()
    event = argv[1] if len(argv) > 1 else ""
    outcome = "silent"
    try:
        raw = hookio.read_stdin((stdin or sys.stdin.buffer))
        home = home_mod.resolve()
        out = dispatch(event, raw, home)
        if out is not None:
            (stdout or sys.stdout.buffer).write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
            outcome = "context"
    except BaseException:  # noqa: BLE001
        outcome = "error"
    hookio.log(f"{event}-venv", outcome, started)
    return 0
