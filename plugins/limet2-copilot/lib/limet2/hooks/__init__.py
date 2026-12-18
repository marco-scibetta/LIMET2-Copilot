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


from limet2.hooks import changelog, context, intent, qdrant_start, snapshot  # noqa: E402 - need Handler defined above

# Steps of an event run in order; one failing step never stops the others.
SESSION_START_STEPS: list[Handler] = [
    changelog.on_session_start,
    context.on_session_start,
    snapshot.inject,
    qdrant_start.on_session_start,
]
POST_TOOL_USE_STEPS: list[Handler] = [changelog.on_post_tool_use, snapshot.inject]


def _chain(steps_name: str) -> Handler:
    def run(inp: hookio.HookInput, home: Path) -> dict | None:
        parts: list[str] = []
        for step in globals()[steps_name]:
            try:
                out = step(inp, home)
            except Exception:  # noqa: BLE001
                continue
            text = out.get("additionalContext") if isinstance(out, dict) else None
            if isinstance(text, str) and text:
                parts.append(text)
        return {"additionalContext": "\n\n".join(parts)} if parts else None

    return run


HANDLERS["sessionStart"] = _chain("SESSION_START_STEPS")
HANDLERS["postToolUse"] = _chain("POST_TOOL_USE_STEPS")
HANDLERS["preCompact"] = snapshot.on_pre_compact
HANDLERS["userPromptSubmitted"] = intent.on_user_prompt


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
