"""Probe hook for TST-19 (0003, T31): records what Copilot CLI passes to plugin hooks.

Usage: probe_hook.py <event> <loc>   (``--child`` runs the detached heartbeat child)

It writes one JSON file per call into PROBE_OUT and never touches anything else, except two
write tests (cwd and COPILOT_PLUGIN_DATA) whose outcome is recorded, never raised.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

OUT = Path(os.environ.get("PROBE_OUT") or Path(os.environ.get("TEMP", ".")) / "l2c-hook-probe" / "out")
ENV_PREFIXES = ("COPILOT_", "CLAUDE_", "PLUGIN_", "LIMET2_", "PROBE_")
HEARTBEAT_SECONDS = 45


def _try_write(path: Path, text: str) -> str:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return "ok"
    except Exception as e:  # noqa: BLE001 - the outcome is the datum
        return f"{type(e).__name__}: {e}"


def _child() -> None:
    log = OUT / "child.log"
    end = time.time() + HEARTBEAT_SECONDS
    with log.open("a", encoding="utf-8") as f:
        f.write(f"start pid={os.getpid()} t={time.time():.3f}\n")
        f.flush()
        while time.time() < end:
            time.sleep(2)
            f.write(f"beat t={time.time():.3f}\n")
            f.flush()
        f.write(f"end t={time.time():.3f}\n")


def _spawn_detached() -> str:
    cmd = [sys.executable, str(Path(__file__).resolve()), "--child"]
    kwargs: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        base = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        for label, flags in (("breakaway", base | 0x01000000), ("plain", base)):
            try:
                subprocess.Popen(cmd, creationflags=flags, close_fds=True, **kwargs)
                return label
            except OSError as e:
                last = f"{label} failed: {e}"
        return last
    subprocess.Popen(cmd, start_new_session=True, close_fds=True, **kwargs)
    return "start_new_session"


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        _child()
        return
    event = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    loc = sys.argv[2] if len(sys.argv) > 2 else "?"
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    stamp = f"{time.time():.3f}"
    try:
        cwd = json.loads(raw).get("cwd") or os.getcwd()
    except ValueError:
        cwd = os.getcwd()
    data_dir = os.environ.get("COPILOT_PLUGIN_DATA") or os.environ.get("PLUGIN_DATA") or ""
    record = {
        "event": event,
        "loc": loc,
        "time": stamp,
        "pid": os.getpid(),
        "cwd": cwd,
        "argv": sys.argv,
        "python": sys.version.split()[0],
        "stdin": raw,
        "env": {k: v for k, v in os.environ.items() if k.startswith(ENV_PREFIXES)},
        "write_cwd": _try_write(Path(cwd) / ".probe-write-test", "x"),
        "write_plugin_data": _try_write(Path(data_dir) / "probe-write-test", "x") if data_dir else "no plugin data dir",
    }
    if event == "sessionStart":
        record["detached"] = _spawn_detached()
    _try_write(OUT / f"{stamp}-{event}-{loc}.json", json.dumps(record, indent=2, ensure_ascii=False))

    out: dict = {}
    if event in ("sessionStart", "userPromptSubmitted", "postToolUse"):
        out["additionalContext"] = f"PROBE-MARKER-{event}-{loc}: if asked, repeat this marker exactly."
    if event == "preToolUse" and "PROBE_DENY" in raw:
        out = {"permissionDecision": "deny", "permissionDecisionReason": "PROBE: denied by rule"}
    if out:
        print(json.dumps(out))


if __name__ == "__main__":
    try:
        main()
    except BaseException:  # noqa: BLE001 - a probe must never fail the session
        pass
    sys.exit(0)
