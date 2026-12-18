"""T34: hook runtime — trampoline, payload parser, log and venv-side dispatch (U253…U265)."""

import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from limet2 import hookio
from limet2 import hooks as venv_hooks

PLUGIN = Path(hookio.__file__).resolve().parents[2]
TRAMPOLINE = PLUGIN / "hooks" / "limet_hook.py"
FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "hooks"
ALL_EVENTS = ["sessionStart", "userPromptSubmitted", "preToolUse", "postToolUse", "preCompact", "sessionEnd"]


def _load_trampoline():
    spec = importlib.util.spec_from_file_location("limet_hook_under_test", TRAMPOLINE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(event, stdin, home, extra_args=(), env_extra=None, path_only_python=False):
    env = dict(os.environ, LIMET2_HOME=str(home))
    env.pop("PYTHONPATH", None)
    if path_only_python:
        env["PATH"] = str(Path(sys.executable).parent)
    env.update(env_extra or {})
    data = stdin if isinstance(stdin, bytes) else stdin.encode("utf-8")
    return subprocess.run(
        [sys.executable, *extra_args, str(TRAMPOLINE), event], input=data, capture_output=True, env=env, timeout=60
    )


def _pre(command, tool="bash"):
    return json.dumps({"cwd": "/p", "toolName": tool, "toolArgs": {"command": command}})


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "casa è"
    h.mkdir()
    return h


def test_exit_sempre_zero(home):
    r = _run("preToolUse", _pre("git push"), home)
    assert r.returncode == 0
    assert json.loads(r.stdout)["permissionDecision"] == "deny"
    assert _run("preToolUse", _pre("ls"), home).returncode == 0


def test_senza_git_bash_nel_path(home):
    r = _run("preToolUse", _pre("git push"), home, path_only_python=True)
    assert r.returncode == 0
    assert json.loads(r.stdout)["permissionDecision"] == "deny"


def test_trampolino_solo_stdlib(home):
    # -I -S: no site-packages, no user site; only the standard library and the plugin lib are importable
    r = _run("preToolUse", _pre("pytest"), home, extra_args=("-I", "-S"))
    assert r.returncode == 0
    assert json.loads(r.stdout)["permissionDecision"] == "deny"


@pytest.mark.parametrize("event", ALL_EVENTS)
def test_json_malformato(home, event):
    for payload in ("{not json", "[1, 2]", '"git push"', "null"):
        r = _run(event, payload, home)
        assert (r.returncode, r.stdout) == (0, b"")


@pytest.mark.parametrize("event", ALL_EVENTS)
def test_stdin_vuoto(home, event):
    r = _run(event, b"", home)
    assert (r.returncode, r.stdout) == (0, b"")


def test_stdin_oltre_1mb(home):
    grande = json.loads(_pre("git push"))
    grande["pad"] = "x" * (hookio.MAX_STDIN + 10)
    r = _run("preToolUse", json.dumps(grande), home)
    assert (r.returncode, r.stdout) == (0, b"")


def test_stdin_esattamente_1mb_e_accettato():
    payload = json.dumps({"cwd": "x", "pad": ""})
    pad = hookio.MAX_STDIN - len(payload.encode())
    exact = json.dumps({"cwd": "x", "pad": "y" * pad}).encode()
    assert len(exact) == hookio.MAX_STDIN
    assert hookio.read_stdin(io.BytesIO(exact)) == exact
    assert hookio.read_stdin(io.BytesIO(exact + b"z")) is None


def test_evento_sconosciuto(home):
    for event in ("inventato", "", "sessionEnd"):
        r = _run(event, _pre("git push"), home)
        assert (r.returncode, r.stdout) == (0, b"")


def test_output_un_solo_oggetto_json(home):
    r = _run("preToolUse", _pre("git push"), home)
    out = r.stdout.decode("utf-8")
    assert out.count("\n") == 0
    assert isinstance(json.loads(out), dict)
    assert r.stderr == b""


def test_parser_camelcase_e_snake_case():
    camel = hookio.parse(
        json.dumps(
            {"cwd": "/p", "toolName": "edit", "toolArgs": {"path": "a"}, "toolResult": {"resultType": "success"}}
        ),
        "postToolUse",
    )
    snake = hookio.parse(
        json.dumps(
            {
                "cwd": "/p",
                "tool_name": "edit",
                "tool_input": {"path": "a"},
                "tool_result": {"result_type": "success"},
            }
        ),
        "postToolUse",
    )
    assert (camel.cwd, camel.tool, camel.args, camel.result_type) == ("/p", "edit", {"path": "a"}, "success")
    assert (snake.cwd, snake.tool, snake.args, snake.result_type) == ("/p", "edit", {"path": "a"}, "success")
    assert (camel.raw_source, snake.raw_source) == ("camel", "snake")


def test_parser_sulle_fixture_registrate():
    camel = hookio.parse((FIXTURES / "post_create_camel.json").read_bytes(), "postToolUse")
    assert (camel.tool, camel.result_type, camel.raw_source) == ("create", "success", "camel")
    assert "proj è prova" in camel.cwd
    snake = hookio.parse((FIXTURES / "post_edit_snake.json").read_bytes(), "postToolUse")
    assert (snake.tool, snake.result_type, snake.raw_source) == ("Edit", "success", "snake")
    patch = hookio.parse((FIXTURES / "post_apply_patch_camel.json").read_bytes(), "postToolUse")
    assert isinstance(patch.args, str) and patch.args.startswith("*** Begin Patch")


def test_toolargs_stringa_json():
    inp = hookio.parse(json.dumps({"toolName": "bash", "toolArgs": json.dumps({"command": "ls"})}), "preToolUse")
    assert inp.args == {"command": "ls"}


def test_parser_campi_assenti_o_di_tipo_errato():
    inp = hookio.parse(json.dumps({"cwd": 5, "toolName": None, "toolResult": "ok"}), "postToolUse")
    assert (inp.cwd, inp.tool, inp.result_type, inp.args) == ("", "", "", None)
    assert hookio.parse(None, "x") is None and hookio.parse(b"\xff\xfe", "x") is None


def test_config_illeggibile_default(home):
    (home / "config.yaml").write_text("hooks: [unclosed\n  : :\n", encoding="utf-8")
    assert hookio.flag(home, "hooks.changelog") is True
    assert hookio.flag(home, "hooks.reminder") is True


def test_config_chiave_valida_sopravvive_a_chiave_rotta(home):
    (home / "config.yaml").write_text("hooks:\n  changelog: no\ninfra:\n  qdrant:\n    port: not-a-number\n", encoding="utf-8")
    assert hookio.flag(home, "hooks.changelog") is False
    assert hookio.flag(home, "hooks.reminder") is True


def test_config_riletta_a_ogni_chiamata(home):
    cfg = home / "config.yaml"
    cfg.write_text("hooks:\n  changelog: no\n", encoding="utf-8")
    assert hookio.flag(home, "hooks.changelog") is False
    cfg.write_text("hooks:\n  changelog: yes\n", encoding="utf-8")
    assert hookio.flag(home, "hooks.changelog") is True


def test_log_senza_testo_comando(home):
    segreto = "git push --force segreto-xyz"
    _run("preToolUse", _pre(segreto), home)
    _run("userPromptSubmitted", json.dumps({"cwd": "/p", "prompt": "prompt-riservato-123"}), home)
    righe = (home / "logs" / "hooks.log").read_text(encoding="utf-8").splitlines()
    assert any(" preToolUse deny " in r and r.split()[-1].endswith("ms") for r in righe)
    testo = "\n".join(righe)
    assert "segreto-xyz" not in testo and "prompt-riservato" not in testo and "git push" not in testo


def test_log_non_scrivibile(home):
    (home / "logs").write_text("sono un file", encoding="utf-8")
    r = _run("preToolUse", _pre("git push"), home)
    assert r.returncode == 0 and json.loads(r.stdout)["permissionDecision"] == "deny"
    hookio.log("x", "silent", 0.0, home=home)  # no exception
    hookio.log("x", "silent", 0.0, home=home / "inesistente")  # home absent: nothing is created
    assert not (home / "inesistente").exists()


def test_log_ruota_oltre_il_limite(home):
    logs = home / "logs"
    logs.mkdir()
    (logs / hookio.LOG_NAME).write_text("x" * (hookio.LOG_MAX_BYTES + 1), encoding="utf-8")
    hookio.log("preToolUse", "deny", 0.0, home=home)
    assert (logs / (hookio.LOG_NAME + ".1")).exists()
    assert len((logs / hookio.LOG_NAME).read_text(encoding="utf-8").splitlines()) == 1


def test_eventi_inoltrati_senza_venv_restano_muti(home):
    r = _run("sessionStart", json.dumps({"cwd": "/p"}), home)
    assert (r.returncode, r.stdout) == (0, b"")


def test_inoltro_al_venv_restituisce_l_output(home, monkeypatch):
    tr = _load_trampoline()
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"], seen["input"], seen["env"] = cmd, kw["input"], kw["env"]
        return subprocess.CompletedProcess(cmd, 0, stdout='{"additionalContext": "ciao è"}'.encode(), stderr=b"")

    from limet2 import launcher

    python = home / "py.exe"
    python.write_text("x")
    monkeypatch.setattr(launcher, "venv_python", lambda paths: python)
    monkeypatch.setattr(tr.subprocess, "run", fake_run)
    monkeypatch.setenv("LIMET2_HOME", str(home))
    payload = json.dumps({"cwd": "/p"}).encode()
    out = io.BytesIO()
    assert tr.main(["x", "sessionStart"], io.BytesIO(payload), out) == 0
    assert json.loads(out.getvalue()) == {"additionalContext": "ciao è"}
    assert seen["cmd"][1:] == ["-m", "limet2.hooks", "sessionStart"]
    assert seen["input"] == payload
    assert seen["env"]["PYTHONPATH"].endswith("lib")


@pytest.mark.parametrize("stdout", [b"", b"not json", b"[1]"])
def test_inoltro_output_non_valido_e_muto(home, monkeypatch, stdout):
    tr = _load_trampoline()
    from limet2 import launcher

    python = home / "py.exe"
    python.write_text("x")
    monkeypatch.setattr(launcher, "venv_python", lambda paths: python)
    monkeypatch.setattr(tr.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr=b""))
    monkeypatch.setenv("LIMET2_HOME", str(home))
    out = io.BytesIO()
    assert tr.main(["x", "postToolUse"], io.BytesIO(b'{"cwd": "/p"}'), out) == 0
    assert out.getvalue() == b""


def test_inoltro_timeout_non_blocca(home, monkeypatch):
    tr = _load_trampoline()
    from limet2 import launcher

    python = home / "py.exe"
    python.write_text("x")

    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 8)

    monkeypatch.setattr(launcher, "venv_python", lambda paths: python)
    monkeypatch.setattr(tr.subprocess, "run", boom)
    monkeypatch.setenv("LIMET2_HOME", str(home))
    out = io.BytesIO()
    assert tr.main(["x", "sessionStart"], io.BytesIO(b'{"cwd": "/p"}'), out) == 0
    assert out.getvalue() == b""
    assert " sessionStart error " in (home / "logs" / "hooks.log").read_text(encoding="utf-8")


def test_dispatch_venv(home, monkeypatch):
    monkeypatch.setitem(venv_hooks.HANDLERS, "postToolUse", lambda inp, h: {"additionalContext": inp.tool})
    raw = json.dumps({"toolName": "edit"}).encode()
    assert venv_hooks.dispatch("postToolUse", raw, home) == {"additionalContext": "edit"}
    assert venv_hooks.dispatch("sessionStart", raw, home) is None
    assert venv_hooks.dispatch("postToolUse", b"{bad", home) is None
    monkeypatch.setitem(venv_hooks.HANDLERS, "postToolUse", lambda inp, h: {})
    assert venv_hooks.dispatch("postToolUse", raw, home) is None

    def boom(inp, h):
        raise RuntimeError("bug")

    monkeypatch.setitem(venv_hooks.HANDLERS, "postToolUse", boom)
    assert venv_hooks.dispatch("postToolUse", raw, home) is None


def test_main_venv_exit_zero_e_un_oggetto(home, monkeypatch):
    monkeypatch.setenv("LIMET2_HOME", str(home))
    monkeypatch.setitem(venv_hooks.HANDLERS, "sessionStart", lambda inp, h: {"additionalContext": "x"})
    out = io.BytesIO()
    assert venv_hooks.main(["m", "sessionStart"], io.BytesIO(b'{"cwd": "/p"}'), out) == 0
    assert json.loads(out.getvalue()) == {"additionalContext": "x"}
    monkeypatch.setitem(venv_hooks.HANDLERS, "sessionStart", lambda inp, h: 1 / 0)
    out = io.BytesIO()
    assert venv_hooks.main(["m", "sessionStart"], io.BytesIO(b'{"cwd": "/p"}'), out) == 0
    assert out.getvalue() == b""
