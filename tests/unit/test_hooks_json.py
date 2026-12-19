"""T39: hooks.json, packaging and coexistence (U305, U316…U322; HK-10, HK-11, HK-01)."""

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from limet2 import hookio
from limet2 import hooks as venv_hooks
from limet2.hooks import changelog

RADICE = Path(__file__).resolve().parents[2]
PLUGIN = RADICE / "plugins" / "limet2-copilot"
HOOKS_JSON = PLUGIN / "com.github.copilot" / "hooks" / "hooks.json"

EVENTS = {"sessionStart", "sessionEnd", "userPromptSubmitted", "preToolUse", "postToolUse", "preCompact"}
# Tool names seen by the probe (DESIGN §3): Claude models use create/edit/powershell, GPT models apply_patch.
CONFIRMED_WRITE_TOOLS = ["create", "edit", "apply_patch"]
CONFIRMED_SHELL_TOOLS = ["powershell", "bash"]


@pytest.fixture(scope="module")
def spec():
    return json.loads(HOOKS_JSON.read_text(encoding="utf-8"))


def entries(spec):
    return [(event, entry) for event, items in spec["hooks"].items() for entry in items]


def test_schema_valido(spec):  # U316
    assert spec["version"] == 1
    assert set(spec) == {"version", "hooks"}
    assert set(spec["hooks"]) <= EVENTS
    for event, entry in entries(spec):
        assert entry["type"] == "command", event
        assert set(entry) <= {"type", "bash", "powershell", "timeoutSec", "matcher"}, event
        assert isinstance(entry["bash"], str) and isinstance(entry["powershell"], str), event
        assert isinstance(entry["timeoutSec"], int) and not isinstance(entry["timeoutSec"], bool), event
        if "matcher" in entry:
            re.compile(entry["matcher"])


def test_varianti_bash_e_powershell(spec):  # U317
    assert entries(spec)
    for event, entry in entries(spec):
        assert entry["bash"].strip() and entry["powershell"].strip(), event
        assert entry["timeoutSec"] == 10, event
        assert entry["bash"].rstrip().endswith("exit 0"), event
        assert entry["powershell"].rstrip().endswith("exit 0"), event
        assert f'limet_hook.py" {event};' in entry["bash"], event
        assert f'limet_hook.py" {event};' in entry["powershell"], event


def test_nessun_percorso_relativo(spec):  # U318
    for event, entry in entries(spec):
        assert '"$r/hooks/limet_hook.py"' in entry["bash"] and '"$r/hooks/limet_hook.py"' in entry["powershell"]
        assert 'r="$COPILOT_PLUGIN_ROOT"' in entry["bash"], event
        assert "$r = $env:COPILOT_PLUGIN_ROOT" in entry["powershell"], event
        for variant in (entry["bash"], entry["powershell"]):
            assert "../" not in variant and "./" not in variant.replace('$r/hooks/', ""), event
            assert "CLAUDE" not in variant.upper(), event


def test_uv_assente_esce_in_silenzio(spec):  # HK-01.2
    for event, entry in entries(spec):
        assert "command -v uv" in entry["bash"] and "|| exit 0" in entry["bash"], event
        assert "Get-Command uv" in entry["powershell"] and "{ exit 0 }" in entry["powershell"], event


def test_no_python_downloads(spec):  # U319
    for event, entry in entries(spec):
        for variant in (entry["bash"], entry["powershell"]):
            assert "uv run --no-project --quiet --no-python-downloads --python 3.12" in variant, event


def hook_payload(root, camel):
    args = {"path": str(root / "src" / "a.py")}
    if camel:
        return {"cwd": str(root), "toolName": "edit", "toolArgs": args, "toolResult": {"resultType": "success"}}
    return {"cwd": str(root), "tool_name": "edit", "tool_input": args, "tool_result": {"result_type": "success"}}


def test_coesistenza_due_scritture_una_riga(tmp_path):  # U320
    root = tmp_path / "proj"
    folder = root / "limet" / "changes" / "0001-x"
    folder.mkdir(parents=True)
    task_list = folder / "TASK_LIST.md"
    task_list.write_text(
        "| # | Titolo | Stato |\n| - | - | - |\n| T1 | Uno | in_progress |\n\n"
        "## Registro modifiche\n\n| Task | File | Tipo | Cosa | Perché | Verifica |\n| - | - | - | - | - | - |\n",
        encoding="utf-8",
    )
    home = tmp_path / "home"
    home.mkdir()
    # The same edit reaches us twice: from the plugin hook (camelCase) and from the other hook set (snake_case).
    for camel in (True, False, True):
        inp = hookio.parse(json.dumps(hook_payload(root, camel)), "postToolUse")
        changelog.on_post_tool_use(inp, home)
    assert task_list.read_text(encoding="utf-8").count("`src/a.py`") == 1


def test_matcher_tool_names(spec):  # U321
    by_event = {event: entry for event, entry in entries(spec)}
    post = by_event["postToolUse"]["matcher"]
    pre = by_event["preToolUse"]["matcher"]
    for tool in CONFIRMED_WRITE_TOOLS:
        assert re.fullmatch(post, tool), tool
    for tool in changelog.WRITE_TOOLS:
        assert re.fullmatch(post, tool), tool
    for tool in CONFIRMED_SHELL_TOOLS:
        assert re.fullmatch(pre, tool), tool
    for tool in ["edit", "create", "view", "apply_patch"]:
        assert not re.fullmatch(pre, tool), tool


def test_registrazione_condizionata(spec):  # U305
    # The probe confirmed that userPromptSubmitted context reaches the model (DEC-55), so it is registered.
    assert "userPromptSubmitted" in spec["hooks"]
    # Every registered event is served: preToolUse by the trampoline guardrail, the others by a venv handler.
    for event in spec["hooks"]:
        assert event == "preToolUse" or event in venv_hooks.HANDLERS, event


def test_packaging_elenca_hooks():  # U322
    import test_packaging as packaging

    assert "plugins/limet2-copilot/com.github.copilot/hooks/hooks.json" in packaging.FILE
    assert "plugins/limet2-copilot/hooks/limet_hook.py" in packaging.FILE
    assert "tests/unit/test_hooks_json.py" in packaging.FILE
    assert "plugins/limet2-copilot/com.github.copilot/hooks" in packaging.CARTELLE


POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")


def run_powershell(command, payload, env):
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", command],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=60,
        env=env,
    )


@pytest.mark.skipif(POWERSHELL is None, reason="PowerShell non disponibile")
def test_powershell_senza_uv_esce_0_senza_output(spec, tmp_path):
    import os

    command = spec["hooks"]["sessionStart"][0]["powershell"]
    empty = tmp_path / "vuota"
    empty.mkdir()
    env = {"COPILOT_PLUGIN_ROOT": str(PLUGIN), "SystemRoot": os.environ.get("SystemRoot", ""), "PATH": str(empty)}
    # On Windows a scanner can disturb a single launch, so failed attempts are retried after a pause.
    for attempt in range(3):
        done = run_powershell(command, {}, env)
        if done.returncode == 0 and done.stdout == b"":
            break
        time.sleep(1 + attempt)
    assert done.returncode == 0, done.stderr
    assert done.stdout == b"", done.stderr


@pytest.mark.skipif(POWERSHELL is None or shutil.which("uv") is None, reason="PowerShell o uv non disponibili")
def test_powershell_guardrail_end_to_end(spec, tmp_path):
    import os

    env = dict(os.environ, COPILOT_PLUGIN_ROOT=str(PLUGIN), LIMET2_HOME=str(tmp_path / "home"))
    env.pop("PYTHONPATH", None)
    payload = {"cwd": str(tmp_path), "toolName": "powershell", "toolArgs": {"command": "git push origin main"}}
    done = run_powershell(spec["hooks"]["preToolUse"][0]["powershell"], payload, env)
    assert done.returncode == 0
    out = json.loads(done.stdout.decode("utf-8"))
    assert out["permissionDecision"] == "deny"
    assert out["permissionDecisionReason"].startswith("LIMET")
    allowed = run_powershell(
        spec["hooks"]["preToolUse"][0]["powershell"],
        dict(payload, toolArgs={"command": "git status"}),
        env,
    )
    assert allowed.returncode == 0 and allowed.stdout.strip() == b""
