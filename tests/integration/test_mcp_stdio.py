"""I01: the three MCP servers start through ``mcp/launch.py`` and speak MCP over stdio (TST-06, ML-02…ML-05).

A real client (the official SDK) talks to each server. The environment is a real venv without
packages, created in a temp home: the servers are stdlib only (the DB driver is imported lazily).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from limet2 import home as home_mod
from limet2 import launcher

RADICE = Path(__file__).resolve().parents[2]
PLUGIN = RADICE / "plugins" / "limet2-copilot"
LAUNCH = PLUGIN / "mcp" / "launch.py"
TIMEOUT = 60

ATTESI = {
    "cerebro": {"cerebro_search", "cerebro_count", "cerebro_list"},
    "db": {"db_query"},
    "graphify": set(),
}


@pytest.fixture(scope="module")
def casa_installata(tmp_path_factory) -> Path:
    """Home with a real empty venv and the environment marker that matches the plugin's uv.lock."""
    casa = tmp_path_factory.mktemp("casa limet2 è")
    percorsi = home_mod.paths(casa)
    home_mod.ensure_dirs(percorsi)
    creato = subprocess.run(
        [sys.executable, "-m", "venv", "--without-pip", str(percorsi.venv)], capture_output=True, text=True
    )
    assert creato.returncode == 0, creato.stderr
    assert launcher.venv_python(percorsi).is_file()
    # The empty venv borrows the packages of the interpreter running the tests (yaml, httpx…).
    cartella = subprocess.run(
        [str(launcher.venv_python(percorsi)), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    (Path(cartella) / "pacchetti_di_prova.pth").write_text(
        sysconfig.get_paths()["purelib"] + "\n", encoding="utf-8"
    )
    impronta = hashlib.sha256((PLUGIN / "uv.lock").read_bytes()).hexdigest()
    percorsi.venv_marker.write_text(json.dumps({"uv_lock_sha256": impronta}), encoding="utf-8")
    return casa


async def _strumenti(casa: Path, nome: str, cwd: Path) -> tuple[str, set[str]]:
    parametri = StdioServerParameters(
        command=sys.executable, args=[str(LAUNCH), nome], env={"LIMET2_HOME": str(casa)}, cwd=str(cwd)
    )
    async with stdio_client(parametri) as (lettura, scrittura):
        async with ClientSession(lettura, scrittura) as sessione:
            iniziale = await asyncio.wait_for(sessione.initialize(), TIMEOUT)
            elenco = await asyncio.wait_for(sessione.list_tools(), TIMEOUT)
    return iniziale.server_info.name, {t.name for t in elenco.tools}


@pytest.mark.parametrize("nome", sorted(ATTESI))
def test_tre_server_via_launcher(casa_installata, nome, tmp_path):
    """I01: ``initialize`` and ``tools/list`` of each server, started the way Copilot CLI starts it."""
    server, strumenti = asyncio.run(_strumenti(casa_installata, nome, tmp_path))
    assert server == f"limet2-{nome}"
    assert strumenti == ATTESI[nome]


def test_senza_ambiente_installato_il_launcher_esce_con_1(tmp_path):
    """No marker: the server does not start and the launcher says how to install (ML-03)."""
    casa = tmp_path / "vuota"
    home_mod.ensure_dirs(home_mod.paths(casa))
    esito = subprocess.run(
        [sys.executable, str(LAUNCH), "cerebro"],
        capture_output=True, text=True, timeout=TIMEOUT, env={**os.environ, "LIMET2_HOME": str(casa)},
    )
    assert esito.returncode == 1
    assert "ambiente non installato" in esito.stderr
    assert esito.stdout == ""
