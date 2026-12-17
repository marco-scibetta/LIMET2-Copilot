"""mcp.json tests (ML-01; BUG-12, BUG-14, BUG-38)."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from limet2 import launcher

RADICE = Path(__file__).resolve().parents[2]
MCP_JSON = RADICE / "plugins" / "limet2-copilot" / "mcp.json"
SCHEMA = RADICE / "tests" / "fixtures" / "schemas" / "mcp.schema.json"
SCHEMA_URL = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"


def _json(percorso: Path) -> dict:
    return json.loads(percorso.read_text(encoding="utf-8"))


def _problemi_guardrail(dati: dict) -> list[str]:
    problemi = []
    for nome, voce in dati["mcpServers"].items():
        if voce.get("command") != "uv":
            problemi.append(f"{nome}: command deve essere uv, non {voce.get('command')!r} (BUG-14)")
        for chiave in ("cwd", "env"):
            if chiave in voce:
                problemi.append(f"{nome}: '{chiave}' non ammesso (BUG-14)")
        args = voce.get("args", [])
        percorsi = [a for a in args if a.endswith(".py")]
        for a in percorsi:
            if not a.startswith("${PLUGIN_ROOT}/"):
                problemi.append(f"{nome}: percorso '{a}' senza ${{PLUGIN_ROOT}} (BUG-12)")
    return problemi


def test_schema():
    validatore = Draft202012Validator(_json(SCHEMA))
    dati = _json(MCP_JSON)
    errori = [e.message for e in validatore.iter_errors(dati)]
    assert not errori, f"mcp.json non valido: {errori}"
    assert dati["$schema"] == SCHEMA_URL

    # The validator must really reject invalid cases.
    assert list(validatore.iter_errors({k: v for k, v in dati.items() if k != "$schema"}))
    senza_command = json.loads(json.dumps(dati))
    del senza_command["mcpServers"]["db"]["command"]
    assert list(validatore.iter_errors(senza_command))


def test_tre_server_argomenti():
    server = _json(MCP_JSON)["mcpServers"]
    assert list(server) == ["cerebro", "db", "graphify"]
    assert set(server) == set(launcher.SERVERS)
    for nome, voce in server.items():
        assert voce == {
            "type": "stdio",
            "command": "uv",
            "args": [
                "run", "--no-project", "--quiet", "--python", launcher.PYTHON_VERSION,
                "${PLUGIN_ROOT}/mcp/launch.py", nome,
            ],
        }  # fmt: skip


def test_guardrail_command_cwd_segreti():
    assert _problemi_guardrail(_json(MCP_JSON)) == []
    testo = MCP_JSON.read_text(encoding="utf-8").lower()
    for vietato in ("password", "secret", "token", "c:\\", "/home/", "\"python\"", "\"py\"", "\"bash\"", "\"sh\""):
        assert vietato not in testo, vietato

    # The guardrail must really catch the cases of BUG-12 and BUG-14.
    voce = {"type": "stdio", "command": "uv", "args": ["run", "${PLUGIN_ROOT}/mcp/launch.py", "db"]}
    base = {"mcpServers": {"db": voce}}
    assert _problemi_guardrail(base) == []
    assert any("BUG-14" in p for p in _problemi_guardrail({"mcpServers": {"db": {**voce, "command": "python"}}}))
    assert any("BUG-14" in p for p in _problemi_guardrail({"mcpServers": {"db": {**voce, "cwd": "./"}}}))
    assert any("BUG-14" in p for p in _problemi_guardrail({"mcpServers": {"db": {**voce, "env": {}}}}))
    senza_radice = {**voce, "args": ["run", "mcp/launch.py", "db"]}
    assert any("BUG-12" in p for p in _problemi_guardrail({"mcpServers": {"db": senza_radice}}))
