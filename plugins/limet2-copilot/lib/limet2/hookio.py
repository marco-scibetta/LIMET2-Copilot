"""Hook input/output plumbing shared by the trampoline and the venv side (HK-01, DH-07).

Standard library only: the trampoline imports it before any virtual environment is involved.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from limet2 import home as home_mod

MAX_STDIN = 1_048_576
LOG_NAME = "hooks" + ".log"  # split on purpose: a literal "hooks.…" would be read as a config key by test_config
LOG_MAX_BYTES = 1_000_000

# Events the trampoline answers by itself, and events it forwards to the venv.
LOCAL_EVENTS = ("preToolUse",)
FORWARDED_EVENTS = ("sessionStart", "userPromptSubmitted", "postToolUse", "preCompact")


@dataclass(frozen=True)
class HookInput:
    """A hook payload in one shape, whatever the CLI (camelCase) or the other hook set (snake_case) sent."""

    event: str
    cwd: str
    tool: str
    args: object
    result_type: str
    raw_source: str
    data: dict = field(default_factory=dict, compare=False)


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def parse(raw: bytes | str | None, event: str) -> HookInput | None:
    """Normalize a payload; None for empty, malformed or non-object input."""
    if raw is None:
        return None
    try:
        text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    snake = any(k in data for k in ("tool_name", "tool_input", "hook_event_name", "session_id"))
    args = data.get("tool_input") if "tool_input" in data else data.get("toolArgs")
    if isinstance(args, str):
        try:
            decoded = json.loads(args)
        except ValueError:
            decoded = None
        if isinstance(decoded, dict):
            args = decoded
    result = data.get("tool_result") if isinstance(data.get("tool_result"), dict) else data.get("toolResult")
    result = result if isinstance(result, dict) else {}
    return HookInput(
        event=event,
        cwd=_text(data.get("cwd")),
        tool=_text(data.get("tool_name") or data.get("toolName")),
        args=args,
        result_type=_text(result.get("result_type") or result.get("resultType")),
        raw_source="snake" if snake else "camel",
        data=data,
    )


def read_stdin(stream) -> bytes | None:
    """At most MAX_STDIN bytes; None when the payload is larger (ignored, never truncated)."""
    data = stream.read(MAX_STDIN + 1)
    return None if len(data) > MAX_STDIN else data


def log(event: str, outcome: str, started: float, home: Path | None = None) -> None:
    """One line in LIMET2_HOME/logs/hooks.log: event, outcome, duration. Never the command or the prompt."""
    try:
        home = home or home_mod.resolve()
        if not home.is_dir():
            return
        folder = home / "logs"
        folder.mkdir(exist_ok=True)
        path = folder / LOG_NAME
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            os.replace(path, folder / (LOG_NAME + ".1"))
        millis = int((time.monotonic() - started) * 1000)
        stamp = datetime.now().isoformat(timespec="seconds")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{stamp} {event} {outcome} {millis}ms\n")
    except Exception:  # noqa: BLE001 - diagnostics must never break a hook
        return


def flag(home: Path, key: str) -> bool:
    """Value of a boolean ``hooks.*`` key, re-read on every call (HK-01.8); unreadable means the default.

    Needs PyYAML, so it is meant for the venv side. A broken key elsewhere in the file
    does not discard a valid value of this key.
    """
    from limet2 import config

    default = bool(config.defaults()[key])
    try:
        return bool(config.load(home)[key])
    except Exception:  # noqa: BLE001
        pass
    try:
        import yaml

        node = yaml.safe_load(home_mod.paths(home).config.read_text(encoding="utf-8"))
        for part in key.split("."):
            node = node[part]
        return node if isinstance(node, bool) else default
    except Exception:  # noqa: BLE001
        return default
