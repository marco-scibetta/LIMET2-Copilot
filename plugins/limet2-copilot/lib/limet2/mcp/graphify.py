"""Minimal ``graphify`` server (GF-01, DC-09): no tools, so ``/mcp`` shows the server instead of an error.

The launcher starts it when the project has no ``graphify-out/graph.json`` or cannot be resolved (the real
``graphify-mcp`` fails at startup without a graph). It does not notice a graph created later: reconnect the server.
"""

from __future__ import annotations

import sys

from limet2 import home as home_mod
from limet2.mcp import rpc

SERVER_NAME = "limet2-graphify"
LOG_NAME = "graphify"


def build_server(log=None) -> rpc.Server:
    return rpc.Server(SERVER_NAME, rpc.plugin_version(), [], log=log)


def main(argv: list[str] | None = None) -> int:
    try:
        home = home_mod.resolve()
    except home_mod.HomeError as e:
        print(f"{rpc.PREFIX} {e}", file=sys.stderr, flush=True)
        return 2
    return rpc.serve_stdio(build_server(rpc.make_logger(home_mod.paths(home).logs, LOG_NAME)))


if __name__ == "__main__":
    sys.exit(main())
