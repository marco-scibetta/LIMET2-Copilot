"""Real setup on a temp home (TST-11): uv sync, Qdrant download and start, then the other modes.

It needs the network (uv packages, Qdrant release) and takes minutes, so it only runs when
selected with ``-m slow``. Qdrant listens on 6433, never on the Docker one (6333); Ollama is
the fake one, reached through ``LIMET2_INFRA__OLLAMA__URL``.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from limet2 import home as home_mod
from limet2 import qdrant_ctl

PORTA = 6433
URL = f"http://127.0.0.1:{PORTA}"
SETUP = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "scripts" / "setup.py"

pytestmark = pytest.mark.slow


def _manca(motivo: str):
    # In CI un prerequisito mancante non deve lasciare il passo verde (AC-05).
    if os.environ.get("LIMET2_CI") == "1":
        pytest.fail(f"CI: {motivo}", pytrace=False)
    pytest.skip(motivo)


@pytest.fixture
def richiede_slow(request):
    if "slow" not in (request.config.getoption("markexpr") or ""):
        pytest.skip("setup reale: lancia con -m slow")
    for programma in ("uv", "git"):
        if shutil.which(programma) is None:
            _manca(f"manca {programma} nel PATH")
    if not qdrant_ctl.port_free(PORTA):
        _manca(f"la porta {PORTA} è occupata")


def lancia(home, fake_url, *argomenti, timeout=1500):
    ambiente = {k: v for k, v in os.environ.items() if k != "UV_PROJECT_ENVIRONMENT"}
    ambiente.update(
        LIMET2_HOME=str(home),
        LIMET2_INFRA__QDRANT__PORT=str(PORTA),
        LIMET2_INFRA__OLLAMA__URL=fake_url,
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONIOENCODING="utf-8",
    )
    r = subprocess.run(
        [sys.executable, str(SETUP), *argomenti],
        env=ambiente,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        stdin=subprocess.DEVNULL,
    )
    return r.returncode, r.stdout + r.stderr


def test_setup_reale_e_modalita(richiede_slow, limet2_home_tmp, fake_ollama, albero_plugin_invariato):
    home = limet2_home_tmp
    percorsi = home_mod.paths(home)
    try:
        codice, testo = lancia(home, fake_ollama.url)
        assert codice == 0, testo
        assert percorsi.venv.is_dir() and percorsi.config.is_file()
        stato = qdrant_ctl.status(percorsi.qdrant, URL, managed=True)
        assert stato.state == qdrant_ctl.ATTIVO, testo

        codice, testo = lancia(home, fake_ollama.url)
        assert codice == 0, testo
        assert "nulla da fare" in testo.lower()

        codice, testo = lancia(home, fake_ollama.url, "--repair")
        assert codice == 0, testo
        assert percorsi.venv.is_dir()
        assert qdrant_ctl.status(percorsi.qdrant, URL, managed=True).state == qdrant_ctl.ATTIVO

        codice, testo = lancia(home, fake_ollama.url, "--sync")
        assert codice == 0, testo

        config = percorsi.config.read_bytes()
        codice, testo = lancia(home, fake_ollama.url, "--uninstall")
        assert codice == 0, testo
        assert not percorsi.venv.exists()
        assert percorsi.config.read_bytes() == config
        assert qdrant_ctl.port_free(PORTA)
    finally:
        qdrant_ctl.stop(percorsi.qdrant)
