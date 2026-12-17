"""probe_mcp: the GAP-09 / GAP-10 probe server (ML-07, U30)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import probe_mcp

SCRIPT = Path(__file__).resolve().parents[1] / "fixtures" / "probe_mcp.py"


def _chiama(env, argv=("probe_mcp.py",), cwd="C:/x"):
    msg = {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "probe_env"}}
    risposta = probe_mcp.gestisci(msg, env, list(argv), cwd)
    assert risposta["id"] == 7
    return json.loads(risposta["result"]["content"][0]["text"])


def test_initialize_list_call():
    r = probe_mcp.gestisci({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}, {}, [], "")
    assert r["result"]["protocolVersion"] == "2025-03-26"
    assert r["result"]["capabilities"] == {"tools": {}}
    r = probe_mcp.gestisci({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {}, [], "")
    assert [t["name"] for t in r["result"]["tools"]] == ["probe_env"]
    assert probe_mcp.gestisci({"jsonrpc": "2.0", "method": "notifications/initialized"}, {}, [], "") is None


def test_valori_solo_copilot_e_plugin():
    env = {
        "PLUGIN_ROOT": "C:/p",
        "COPILOT_SESSION_CWD": "C:/sessione",
        "LIMET2_HOME": "C:/segreto-home",
        "CLAUDE_X": "valore-claude",
        "SECRET_X": "valore-segreto",
    }
    out = _chiama(env)
    assert out["nomi"] == ["CLAUDE_X", "COPILOT_SESSION_CWD", "LIMET2_HOME", "PLUGIN_ROOT"]
    assert out["valori"] == {"COPILOT_SESSION_CWD": "C:/sessione", "PLUGIN_ROOT": "C:/p"}
    assert out["COPILOT_SESSION_CWD_presente"] is True
    testo = json.dumps(out)
    for nascosto in ("valore-segreto", "valore-claude", "C:/segreto-home", "SECRET_X"):
        assert nascosto not in testo


def test_espansione_dei_segnaposto():
    env = {"PROBE_SESSION_CWD": "${COPILOT_SESSION_CWD}"}
    out = _chiama(env, argv=["probe_mcp.py", "--probe-cwd=${COPILOT_SESSION_CWD}"])
    assert out["espande_in_env"] is False
    assert out["espande_in_args"] is False
    env = {"PROBE_SESSION_CWD": "C:/p è/x"}
    out = _chiama(env, argv=["probe_mcp.py", "--probe-cwd=C:/p è/x"])
    assert out["espande_in_env"] is True
    assert out["espande_in_args"] is True
    assert out["PROBE_ARG_CWD"] == "C:/p è/x"


def test_senza_variabili_ne_argomenti():
    out = _chiama({})
    assert out["COPILOT_SESSION_CWD_presente"] is False
    assert out["espande_in_env"] is False
    assert out["espande_in_args"] is False
    assert out["PROBE_ARG_CWD"] is None


def test_metodo_e_tool_sconosciuti():
    r = probe_mcp.gestisci({"jsonrpc": "2.0", "id": 3, "method": "foo"}, {}, [], "")
    assert r["error"]["code"] == -32601
    r = probe_mcp.gestisci({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "altro"}}, {}, [], "")
    assert r["error"]["code"] == -32602


def test_processo_stdio_senza_byte_estranei(tmp_path):
    righe = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "probe_env"}},
    ]
    entrata = "\n".join(json.dumps(r) for r in righe) + "\n"
    env = {**os.environ, "SECRET_X": "valore-segreto", "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.run(
        [sys.executable, str(SCRIPT)], input=entrata.encode(), capture_output=True, cwd=tmp_path, env=env, timeout=30
    )
    assert p.returncode == 0
    assert p.stderr == b""
    messaggi = [json.loads(r) for r in p.stdout.decode("utf-8").splitlines()]
    assert [m["id"] for m in messaggi] == [1, 2]
    out = json.loads(messaggi[1]["result"]["content"][0]["text"])
    assert Path(out["cwd"]).resolve() == tmp_path.resolve()
    assert "valore-segreto" not in p.stdout.decode("utf-8")
