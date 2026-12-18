"""B02 (TST-21): latency of the hook processes on the reference machine (SPEC-hook HK-12.1).

Measures the Python process of each hook (interpreter start included, the CLI shell start is not),
with the test interpreter standing in for the plugin venv. Not for CI. Run it with ``-s``:

    pytest tests/bench/test_bench_hooks.py -m slow -s
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from limet2 import config

pytestmark = [pytest.mark.slow]

RUNS = 15
P95_MS = 500
P95_SESSION_START_MS = 1500  # includes the real detached Qdrant starter spawn
RADICE = Path(__file__).resolve().parents[2]
PLUGIN = RADICE / "plugins" / "limet2-copilot"

TASK_LIST = """| # | Titolo | Stato |
| - | ------ | ----- |
| T1 | Uno | done |
| T2 | Due | in_progress |
| T3 | Tre | pending |

## Registro modifiche

| Task | File | Tipo | Cosa | Perché | Verifica |
| ---- | ---- | ---- | ---- | ------ | -------- |
"""


@pytest.fixture(scope="module")
def ambiente(tmp_path_factory):
    base = tmp_path_factory.mktemp("bench-hooks")
    home = base / "home"
    home.mkdir()
    config.write_defaults(home)
    root = base / "proj"
    folder = root / "limet" / "changes" / "0001-x"
    folder.mkdir(parents=True)
    (folder / "TASK_LIST.md").write_text(TASK_LIST, encoding="utf-8")
    (home / "projects.json").write_text(json.dumps({"demo": {"root": str(root)}}), encoding="utf-8")
    env = dict(os.environ, LIMET2_HOME=str(home), PYTHONPATH=str(PLUGIN / "lib"), PYTHONDONTWRITEBYTECODE="1")
    env.pop("COPILOT_PLUGIN_DATA", None)
    return {"home": home, "root": root, "env": env}


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def _measure(command: list[str], payload: dict, env: dict) -> list[float]:
    raw = json.dumps(payload).encode()
    times = []
    for _ in range(RUNS + 1):
        start = time.perf_counter()
        done = subprocess.run(command, input=raw, capture_output=True, env=env, timeout=30)
        times.append((time.perf_counter() - start) * 1000)
        assert done.returncode == 0
    return times[1:]  # the first run warms the disk cache


def _check(label: str, times: list[float]) -> None:
    p95 = _percentile(times, 0.95)
    print(f"BENCH hook {label}: median {sorted(times)[len(times) // 2]:.0f} ms, p95 {p95:.0f} ms, max {max(times):.0f} ms")
    limit = P95_SESSION_START_MS if label == "sessionStart" else P95_MS
    assert p95 < limit, f"{label}: p95 {p95:.0f} ms (limit {limit} ms)"


@pytest.mark.parametrize("event", ["sessionStart", "userPromptSubmitted", "preCompact"])
def test_latenza_evento_venv(ambiente, event):
    payload = {"cwd": str(ambiente["root"]), "prompt": "aggiungi una nuova funzionalità"}
    _check(event, _measure([sys.executable, "-m", "limet2.hooks", event], payload, ambiente["env"]))


def test_latenza_post_tool_use(ambiente):
    payload = {
        "cwd": str(ambiente["root"]),
        "toolName": "edit",
        "toolArgs": {"path": str(ambiente["root"] / "src" / "a.py")},
        "toolResult": {"resultType": "success"},
    }
    _check("postToolUse", _measure([sys.executable, "-m", "limet2.hooks", "postToolUse"], payload, ambiente["env"]))


def test_latenza_guardrail_trampolino(ambiente):
    payload = {"cwd": str(ambiente["root"]), "toolName": "powershell", "toolArgs": {"command": "git push origin main"}}
    command = [sys.executable, str(PLUGIN / "hooks" / "limet_hook.py"), "preToolUse"]
    _check("preToolUse (trampolino)", _measure(command, payload, ambiente["env"]))
