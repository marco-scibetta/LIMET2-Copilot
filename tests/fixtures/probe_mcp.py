"""Probe MCP server (ML-07, T17): tells what Copilot CLI hands to a plugin MCP server.

Stdlib only. One tool, ``probe_env``, reports the cwd, the argv and the environment
variables relevant to GAP-09 and GAP-10. Values are shown only for ``COPILOT_*`` and
``PLUGIN_*`` variables and for the two probe placeholders; any other variable is
reported by name only, or not at all.
"""

import json
import os
import sys

NOME_TOOL = "probe_env"
PREFISSI_NOMI = ("COPILOT_", "CLAUDE_", "LIMET2_", "PLUGIN_")
PREFISSI_VALORI = ("COPILOT_", "PLUGIN_")
PREFISSO_ARG = "--probe-cwd="
PROTOCOLLO = "2025-06-18"


def _espanso(valore):
    # A placeholder that Copilot did not expand stays literal ("${...}").
    return bool(valore) and not valore.startswith("${")


def risposta_probe_env(env, argv, cwd):
    nomi = sorted(n for n in env if n.startswith(PREFISSI_NOMI))
    valori = {n: env[n] for n in nomi if n.startswith(PREFISSI_VALORI)}
    arg_cwd = next((a[len(PREFISSO_ARG):] for a in argv if a.startswith(PREFISSO_ARG)), None)
    sessione = env.get("PROBE_SESSION_CWD")
    return {
        "cwd": cwd,
        "argv": list(argv),
        "nomi": nomi,
        "valori": valori,
        "PROBE_SESSION_CWD": sessione,
        "PROBE_ARG_CWD": arg_cwd,
        "COPILOT_SESSION_CWD_presente": "COPILOT_SESSION_CWD" in env,
        "espande_in_env": _espanso(sessione),
        "espande_in_args": _espanso(arg_cwd),
    }


def gestisci(messaggio, env, argv, cwd):
    """Return the JSON-RPC response for a message, or None for notifications."""
    metodo = messaggio.get("method")
    id_ = messaggio.get("id")
    if id_ is None:
        return None
    if metodo == "initialize":
        proto = (messaggio.get("params") or {}).get("protocolVersion") or PROTOCOLLO
        risultato = {
            "protocolVersion": proto,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "probe-limet2", "version": "0.0.0"},
        }
    elif metodo == "ping":
        risultato = {}
    elif metodo == "tools/list":
        risultato = {"tools": [{
            "name": NOME_TOOL,
            "description": "Reports cwd, argv and Copilot/plugin variables seen by this server.",
            "inputSchema": {"type": "object", "properties": {}},
        }]}
    elif metodo == "tools/call":
        if (messaggio.get("params") or {}).get("name") != NOME_TOOL:
            return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32602, "message": "tool sconosciuto"}}
        testo = json.dumps(risposta_probe_env(env, argv, cwd), ensure_ascii=False)
        risultato = {"content": [{"type": "text", "text": testo}], "isError": False}
    else:
        return {"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": "metodo non supportato"}}
    return {"jsonrpc": "2.0", "id": id_, "result": risultato}


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for riga in sys.stdin:
        riga = riga.strip()
        if not riga:
            continue
        try:
            messaggio = json.loads(riga)
        except ValueError:
            continue
        if not isinstance(messaggio, dict):
            continue
        risposta = gestisci(messaggio, os.environ, sys.argv, os.getcwd())
        if risposta is not None:
            sys.stdout.write(json.dumps(risposta, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
