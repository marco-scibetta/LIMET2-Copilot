"""GF-01: server ``graphify`` minimo (U121, U124). Il comando e la scelta del progetto sono provati in ``test_launcher.py``."""

import json
import os
import subprocess
import sys

from limet2 import home as home_mod
from limet2.mcp import graphify, rpc

LIB = home_mod.PLUGIN_DIR / "lib"


def chiama(server, metodo, parametri=None):
    return server.handle_line(json.dumps({"jsonrpc": "2.0", "id": 1, "method": metodo, "params": parametri or {}}))


def test_stub_tools_vuoti():
    server = graphify.build_server()
    assert chiama(server, "tools/list")["result"] == {"tools": []}
    iniziale = chiama(server, "initialize", {"protocolVersion": "2025-03-26"})["result"]
    assert iniziale["capabilities"] == {"tools": {}} and iniziale["serverInfo"]["name"] == "limet2-graphify"
    assert chiama(server, "tools/call", {"name": "query_graph", "arguments": {}})["error"]["code"] == rpc.INVALID_PARAMS


def test_main_senza_home(monkeypatch, capsys):
    def senza(*a, **k):
        raise home_mod.HomeError("LIMET2_HOME non valido")

    monkeypatch.setattr(home_mod, "resolve", senza)
    assert graphify.main() == 2
    assert "LIMET2_HOME non valido" in capsys.readouterr().err


def test_senza_grafo_server_minimo(tmp_path):
    """The real process: a project without graph gets a server that answers and has no tools (U121)."""
    home = tmp_path / "home"
    ambiente = {**os.environ, "PYTHONPATH": str(LIB), "LIMET2_HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}
    richieste = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    r = subprocess.run(
        [sys.executable, "-m", "limet2.mcp.graphify"],
        input="".join(json.dumps(m) + "\n" for m in richieste),
        capture_output=True,
        text=True,
        env=ambiente,
        timeout=30,
    )
    assert r.returncode == 0, r.stderr
    risposte = [json.loads(riga) for riga in r.stdout.splitlines()]
    assert [x["id"] for x in risposte] == [1, 2] and risposte[1]["result"] == {"tools": []}
