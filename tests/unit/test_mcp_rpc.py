"""JSON-RPC server tests (CS-01; U31…U36)."""

import io
import json
import socket
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from limet2.mcp import rpc

RADICE = Path(__file__).resolve().parents[2]
LIB = RADICE / "plugins" / "limet2-copilot" / "lib"
SCHEMA = {"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"]}


def _eco(args):
    return {"eco": args, "testo": "perché è così"}


def _rotto(args):
    raise RuntimeError("segreto-nel-dettaglio")


def _atteso(args):
    raise rpc.ToolError("limit fuori intervallo")


@pytest.fixture
def log():
    righe = []
    return righe


@pytest.fixture
def server(log):
    tools = [
        rpc.Tool("eco", "Eco", SCHEMA, _eco),
        rpc.Tool("rotto", "Solleva", {"type": "object"}, _rotto),
        rpc.Tool("atteso", "Errore atteso", {"type": "object"}, _atteso),
    ]
    return rpc.Server("limet2-prova", "9.9.9", tools, log=lambda livello, testo: log.append((livello, testo)))


def chiedi(server, metodo, params=None, id=1):
    messaggio = {"jsonrpc": "2.0", "id": id, "method": metodo}
    if params is not None:
        messaggio["params"] = params
    return server.handle_line(json.dumps(messaggio))


def test_initialize_eco_versione(server):
    r = chiedi(server, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}})
    assert r["id"] == 1 and r["jsonrpc"] == "2.0"
    assert r["result"] == {
        "protocolVersion": "2025-06-18",
        "capabilities": {"tools": {}},
        "serverInfo": {"name": "limet2-prova", "version": "9.9.9"},
    }
    for params in (None, {}, {"protocolVersion": ""}, {"protocolVersion": 5}):
        assert chiedi(server, "initialize", params)["result"]["protocolVersion"] == rpc.DEFAULT_PROTOCOL


def test_tools_list(server):
    r = chiedi(server, "tools/list")["result"]["tools"]
    assert [t["name"] for t in r] == ["eco", "rotto", "atteso"]
    assert r[0] == {"name": "eco", "description": "Eco", "inputSchema": SCHEMA}
    assert all(t["inputSchema"]["type"] == "object" for t in r)


def test_metodo_sconosciuto_32601(server):
    r = chiedi(server, "foo/bar", {"a": 1}, id="x1")
    assert r["id"] == "x1" and r["error"]["code"] == -32601 and "foo/bar" in r["error"]["message"]
    assert "result" not in r
    # an unknown notification (no id) is ignored
    assert server.handle_line(json.dumps({"jsonrpc": "2.0", "method": "foo/bar"})) is None


def test_json_rotto_32700_resta_vivo(server):
    r = server.handle_line("{non json")
    assert r == {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON non valido"}}
    assert chiedi(server, "ping")["result"] == {}
    assert server.handle_line("[1, 2]")["error"]["code"] == -32600
    assert server.handle_line('"testo"')["error"]["code"] == -32600
    assert server.handle_line(json.dumps({"id": 3}))["error"]["code"] == -32600
    assert server.handle_line(json.dumps({"id": 3, "method": "ping", "params": [1]}))["error"]["code"] == -32602


def test_initialize_senza_connessioni(server, monkeypatch):
    def vietato(*a, **k):
        raise AssertionError("initialize non deve aprire connessioni")

    monkeypatch.setattr(socket.socket, "connect", vietato)
    monkeypatch.setattr(socket, "create_connection", vietato)
    assert "result" in chiedi(server, "initialize", {"protocolVersion": "2025-06-18"})
    assert "result" in chiedi(server, "tools/list")

    # Importing the module pulls in no service client.
    codice = (
        f"import sys; sys.path.insert(0, {str(LIB)!r}); import limet2.mcp.rpc; "
        "print(sorted(m for m in sys.modules if m.startswith('limet2.')))"
    )
    r = subprocess.run([sys.executable, "-I", "-B", "-c", codice], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    caricati = eval(r.stdout)
    assert "limet2.qdrant" not in caricati and "limet2.embed" not in caricati
    assert set(caricati) <= {"limet2.mcp", "limet2.mcp.rpc", "limet2"}


def test_eccezione_tool_isError(server, log):
    r = chiedi(server, "tools/call", {"name": "rotto", "arguments": {}})["result"]
    assert r["isError"] is True
    testo = json.loads(r["content"][0]["text"])
    assert testo == {"error": rpc.GENERIC_ERROR}
    assert "segreto-nel-dettaglio" not in r["content"][0]["text"]  # the detail goes only to the log
    assert log and log[0][0] == "ERROR" and "segreto-nel-dettaglio" in log[0][1]
    # the next call is answered normally
    ok = chiedi(server, "tools/call", {"name": "eco", "arguments": {"x": 1}}, id=2)["result"]
    assert ok["isError"] is False


def test_errore_atteso_con_messaggio(server, log):
    r = chiedi(server, "tools/call", {"name": "atteso"})["result"]
    assert r["isError"] is True
    assert json.loads(r["content"][0]["text"]) == {"error": "limit fuori intervallo"}
    assert log == []


def test_risultato_tool_json_in_text(server):
    r = chiedi(server, "tools/call", {"name": "eco", "arguments": {"x": 7}}, id=0)
    assert r["id"] == 0
    blocchi = r["result"]["content"]
    assert len(blocchi) == 1 and blocchi[0]["type"] == "text"
    assert json.loads(blocchi[0]["text"]) == {"eco": {"x": 7}, "testo": "perché è così"}
    assert "perché" in blocchi[0]["text"]  # no \u escapes


def test_tools_call_input_non_valido(server):
    for params, frammento in (
        ({"name": "non-esiste"}, "sconosciuto"),
        ({}, "sconosciuto"),
        ({"name": 5}, "sconosciuto"),
        ({"name": "eco", "arguments": [1]}, "oggetto"),
    ):
        r = chiedi(server, "tools/call", params)
        assert r["error"]["code"] == -32602 and frammento in r["error"]["message"]
    # missing arguments are an empty object
    assert chiedi(server, "tools/call", {"name": "eco"})["result"]["isError"] is False


def test_notifiche_e_righe_vuote(server):
    assert server.handle_line(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})) is None
    assert server.handle_line("") is None and server.handle_line("  \r\n") is None
    assert chiedi(server, "ping")["result"] == {}
    assert server.handle_line("\ufeff" + json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}))["result"] == {}


def test_logger_rotto_non_ferma(log):
    def guasto(livello, testo):
        raise OSError("disco pieno")

    s = rpc.Server("n", "1", [rpc.Tool("rotto", "", {"type": "object"}, _rotto)], log=guasto)
    assert chiedi(s, "tools/call", {"name": "rotto"})["result"]["isError"] is True


def test_nomi_duplicati():
    t = rpc.Tool("a", "", {"type": "object"}, _eco)
    with pytest.raises(ValueError):
        rpc.Server("n", "1", [t, t])


def test_serve_righe_e_fine_stdin(server):
    ingresso = io.StringIO(
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n"
        "non json\n"
        + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n"
    )
    uscita = io.StringIO()
    assert rpc.serve(server, ingresso, uscita) == 0
    righe = uscita.getvalue().splitlines()
    assert [json.loads(r).get("id") for r in righe] == [1, None, 2]
    assert "error" in json.loads(righe[1])


def test_tool_result_formato():
    assert rpc.tool_result({"a": [1, "è"]}) == {
        "content": [{"type": "text", "text": '{"a":[1,"è"]}'}],
        "isError": False,
    }
    assert rpc.tool_result("x", True)["isError"] is True


def test_plugin_version_da_plugin_json():
    atteso = json.loads((RADICE / "plugins" / "limet2-copilot" / "plugin.json").read_text(encoding="utf-8"))["version"]
    assert rpc.plugin_version() == atteso


SERVER_PROVA = textwrap.dedent(
    """
    import sys
    sys.path.insert(0, {lib!r})
    from limet2.mcp import rpc

    def parla(args):
        print("rumore su stdout del tool")
        return {{"ok": True}}

    s = rpc.Server("prova", "1.0", [rpc.Tool("parla", "", {{"type": "object"}}, parla)])
    sys.exit(rpc.serve_stdio(s))
    """
)


def test_serve_stdio_processo_reale(tmp_path, albero_plugin_invariato):
    programma = tmp_path / "server prova è.py"
    programma.write_text(SERVER_PROVA.format(lib=str(LIB)), encoding="utf-8")
    richieste = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "parla", "arguments": {}}},
    ]
    ingresso = ("\n".join(json.dumps(r, ensure_ascii=False) for r in richieste) + "\n").encode("utf-8")
    r = subprocess.run([sys.executable, "-B", str(programma)], input=ingresso, capture_output=True, timeout=30)
    assert r.returncode == 0, r.stderr
    righe = r.stdout.decode("utf-8").splitlines()
    assert len(righe) == 2  # the tool's print() did not reach the protocol
    assert all(json.loads(riga)["jsonrpc"] == "2.0" for riga in righe)
    assert b"rumore su stdout del tool" in r.stderr
    assert not r.stdout.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in r.stdout


def test_make_logger_scrive_file_e_stderr(tmp_path, capsys):
    logs = tmp_path / "logs"
    logs.mkdir()
    rpc.make_logger(logs, "prova")("INFO", "ciao è")
    riga = (logs / "mcp-prova.log").read_text(encoding="utf-8").splitlines()
    assert len(riga) == 1
    stampa, livello, nome, messaggio = riga[0].split(" ", 3)
    assert livello == "INFO" and nome == "prova" and messaggio == "ciao è" and "T" in stampa
    assert "ciao è" in capsys.readouterr().err


def test_make_logger_senza_cartella_non_crea_nulla(tmp_path, capsys):
    rpc.make_logger(tmp_path / "logs", "prova")("ERROR", "x")
    assert not (tmp_path / "logs").exists() and "x" in capsys.readouterr().err


def test_make_logger_ruota_a_1_mb(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "mcp-prova.log").write_bytes(b"a" * (rpc.LOG_MAX_BYTES + 1))
    rpc.make_logger(logs, "prova")("INFO", "nuovo")
    assert (logs / "mcp-prova.log.1").stat().st_size == rpc.LOG_MAX_BYTES + 1
    assert "nuovo" in (logs / "mcp-prova.log").read_text(encoding="utf-8")
