"""Hook trampoline: the single entry point of every hook (HK-01, DH-01).

Standard library only. It never fails the session: exit code 0 and either no output or
exactly one JSON object. ``preToolUse`` is answered here by the guardrail; the other
events are forwarded to the plugin venv (``python -m limet2.hooks <event>``).
Usage: ``python limet_hook.py <event>`` with the payload on standard input.
"""

import sys

sys.dont_write_bytecode = True

import json
import os
import subprocess
import time
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))

CHILD_TIMEOUT = 8


def forward(event: str, raw: bytes, plugin_root: Path) -> dict | None:
    from limet2 import home as home_mod
    from limet2 import launcher

    paths = home_mod.paths(home_mod.resolve())
    python = launcher.venv_python(paths)
    if not python.is_file():
        return None
    done = subprocess.run(
        [str(python), "-m", "limet2.hooks", event],
        input=raw,
        capture_output=True,
        timeout=CHILD_TIMEOUT,
        env=launcher.build_env(os.environ, plugin_root),
    )
    try:
        out = json.loads(done.stdout.decode("utf-8")) if done.stdout.strip() else None
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


def handle(event: str, raw: bytes | None, plugin_root: Path = PLUGIN_ROOT) -> dict | None:
    from limet2 import guardrail, hookio

    inp = hookio.parse(raw, event)
    if inp is None:
        return None
    if event == "preToolUse":
        return guardrail.decide(inp.tool, inp.args)
    if event in hookio.FORWARDED_EVENTS:
        return forward(event, raw, plugin_root)
    return None


def main(argv: list, stdin=None, stdout=None) -> int:
    started = time.monotonic()
    event = argv[1] if len(argv) > 1 else ""
    outcome = "silent"
    try:
        from limet2 import hookio

        raw = hookio.read_stdin(stdin or sys.stdin.buffer)
        out = handle(event, raw)
        if out is not None:
            (stdout or sys.stdout.buffer).write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
            outcome = out.get("permissionDecision") if out.get("permissionDecision") in ("deny", "ask") else "context"
    except BaseException:  # noqa: BLE001 - a hook must never fail the session
        outcome = "error"
    try:
        from limet2 import hookio

        hookio.log(event, outcome, started)
    except BaseException:  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv)
        sys.stdout.flush()
    except BaseException:  # noqa: BLE001
        code = 0
    sys.exit(0)
