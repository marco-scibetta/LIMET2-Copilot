"""Minimal MCP server over JSON-RPC 2.0 on stdio (CS-01). Standard library only.

One JSON message per line, UTF-8 without BOM. Nothing but protocol messages goes to stdout.
Importing this module opens no connection and starts no thread.
"""

from __future__ import annotations

import io
import json
import os
import sys
import traceback
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, TextIO

DEFAULT_PROTOCOL = "2024-11-05"
PREFIX = "LIMET2-Copilot:"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

GENERIC_ERROR = "errore interno del server; il dettaglio è nel log"


class ToolError(Exception):
    """Expected failure of a tool (bad input, service down, project not found): isError with this text."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict
    func: Callable[[dict], Any]  # receives the arguments, returns a JSON-serializable value


def tool_result(obj: Any, is_error: bool = False) -> dict:
    """Result of tools/call: the value is serialized as JSON inside one text block."""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return {"content": [{"type": "text", "text": text}], "isError": bool(is_error)}


def plugin_version() -> str:
    """Version from plugin.json, read from the file location (the server's cwd is not the plugin)."""
    manifest = Path(__file__).resolve().parents[3] / "plugin.json"
    try:
        version = json.loads(manifest.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return "0.0.0"
    return version if isinstance(version, str) and version else "0.0.0"


def _stderr_log(level: str, message: str) -> None:
    print(f"{PREFIX} {level} {message}", file=sys.stderr, flush=True)


LOG_MAX_BYTES = 1_000_000


def make_logger(logs_dir: Path, name: str) -> Callable[[str, str], None]:
    """Logger of a server: standard error plus ``<logs_dir>/mcp-<name>.log`` (rotated at 1 MB).

    The file is best effort: it is written only if ``logs_dir`` exists and any error is ignored.
    """
    target = Path(logs_dir) / f"mcp-{name}.log"

    def log(level: str, message: str) -> None:
        _stderr_log(level, message)
        try:
            if not target.parent.is_dir():
                return
            if target.exists() and target.stat().st_size > LOG_MAX_BYTES:
                os.replace(target, target.with_name(target.name + ".1"))
            stamp = datetime.now().astimezone().isoformat(timespec="seconds")
            with target.open("a", encoding="utf-8") as f:
                f.write(f"{stamp} {level} {name} {message}\n")
        except OSError:
            pass

    return log


class Server:
    def __init__(
        self,
        name: str,
        version: str,
        tools: list[Tool] | tuple[Tool, ...] = (),
        log: Callable[[str, str], None] | None = None,
    ) -> None:
        self.name = name
        self.version = version
        self.tools = {t.name: t for t in tools}
        if len(self.tools) != len(tools):
            raise ValueError("nomi dei tool duplicati")
        self._log = log or _stderr_log

    def log(self, level: str, message: str) -> None:
        try:
            self._log(level, message)
        except Exception:  # a broken logger must never stop the server
            pass

    def handle_line(self, line: str) -> dict | None:
        """Handle one input line; returns the response, or None when nothing must be sent."""
        line = line.strip().lstrip("\ufeff")
        if not line:
            return None
        try:
            message = json.loads(line)
        except ValueError:
            return _error(None, PARSE_ERROR, "JSON non valido")
        if not isinstance(message, dict):
            return _error(None, INVALID_REQUEST, "richiesta non valida")
        return self.handle(message)

    def handle(self, message: dict) -> dict | None:
        is_request = "id" in message
        request_id = message.get("id")
        method = message.get("method")
        if not isinstance(method, str):
            return _error(request_id, INVALID_REQUEST, "metodo mancante") if is_request else None
        if not is_request:
            return None  # notifications (initialized, cancelled, unknown ones) get no answer
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return _error(request_id, INVALID_PARAMS, "params deve essere un oggetto")
        try:
            if method == "initialize":
                return _result(request_id, self._initialize(params))
            if method == "ping":
                return _result(request_id, {})
            if method == "tools/list":
                return _result(request_id, {"tools": [_describe(t) for t in self.tools.values()]})
            if method == "tools/call":
                return self._call(request_id, params)
        except Exception:
            self.log("ERROR", f"errore nel metodo {method}: {traceback.format_exc()}")
            return _error(request_id, INTERNAL_ERROR, GENERIC_ERROR)
        return _error(request_id, METHOD_NOT_FOUND, f"metodo non trovato: {method}")

    def _initialize(self, params: dict) -> dict:
        requested = params.get("protocolVersion")
        return {
            "protocolVersion": requested if isinstance(requested, str) and requested else DEFAULT_PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": self.name, "version": self.version},
        }

    def _call(self, request_id: Any, params: dict) -> dict:
        name = params.get("name")
        tool = self.tools.get(name) if isinstance(name, str) else None
        if tool is None:
            return _error(request_id, INVALID_PARAMS, f"tool sconosciuto: {name}")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _error(request_id, INVALID_PARAMS, "arguments deve essere un oggetto")
        try:
            return _result(request_id, tool_result(tool.func(arguments)))
        except ToolError as exc:
            return _result(request_id, tool_result({"error": str(exc)}, is_error=True))
        except Exception:
            self.log("ERROR", f"eccezione nel tool {name}: {traceback.format_exc()}")
            return _result(request_id, tool_result({"error": GENERIC_ERROR}, is_error=True))


def _describe(tool: Tool) -> dict:
    return {"name": tool.name, "description": tool.description, "inputSchema": tool.input_schema}


def _result(request_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def serve(server: Server, stdin: TextIO, stdout: TextIO) -> int:
    """Read lines until EOF and answer each one; returns 0 at the end of stdin."""
    for line in stdin:
        response = server.handle_line(line)
        if response is None:
            continue
        stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
        stdout.flush()
    return 0


def serve_stdio(server: Server) -> int:
    """Serve on the process stdio with fixed UTF-8; print() in tool code goes to stderr, not to the protocol."""
    stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace", newline="\n")
    stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", newline="\n", write_through=True)
    protocol_stdout, sys.stdout = sys.stdout, sys.stderr
    try:
        return serve(server, stdin, stdout)
    finally:
        sys.stdout = protocol_stdout
        stdout.detach()
        stdin.detach()
