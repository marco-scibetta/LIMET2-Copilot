"""LIMET2_HOME resolution and layout tests (CD-01, CD-02; TST-01, TST-16, TST-22)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from limet2 import home as h

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot"
NOME_STRANO = "l2c è dati"  # spaces and a non-ASCII character (TST-22)


@pytest.fixture(autouse=True)
def ambiente_pulito(monkeypatch, tmp_path):
    monkeypatch.delenv("LIMET2_HOME", raising=False)
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "utente"))
    monkeypatch.setenv("HOME", str(tmp_path / "utente"))


def test_resolve_variabile(monkeypatch, tmp_path):
    atteso = tmp_path / NOME_STRANO
    monkeypatch.setenv("LIMET2_HOME", str(atteso))
    assert h.resolve() == atteso


def test_resolve_default(tmp_path):
    assert h.resolve() == tmp_path / "utente" / ".limet2-copilot"


@pytest.mark.parametrize("valore", ["", "   "])
def test_resolve_vuota_usa_default(monkeypatch, tmp_path, valore):
    monkeypatch.setenv("LIMET2_HOME", valore)
    assert h.resolve() == tmp_path / "utente" / ".limet2-copilot"


def test_resolve_tilde_espansa(monkeypatch, tmp_path):
    monkeypatch.setenv("LIMET2_HOME", "~/dati")
    assert h.resolve() == tmp_path / "utente" / "dati"


@pytest.mark.parametrize("valore", ["dati", r".\dati", "../dati"])
def test_resolve_relativo_rifiutato(monkeypatch, valore):
    monkeypatch.setenv("LIMET2_HOME", valore)
    with pytest.raises(h.HomeError, match="percorso relativo non ammesso"):
        h.resolve()


def test_resolve_dentro_plugin_rifiutato(monkeypatch):
    for dentro in (PLUGIN, PLUGIN / "dati", PLUGIN / "lib" / "limet2" / "x"):
        monkeypatch.setenv("LIMET2_HOME", str(dentro))
        with pytest.raises(h.HomeError, match="RF-16"):
            h.resolve()


def _collegamento_a_cartella(link: Path, destinazione: Path) -> None:
    """Create a directory link; on Windows fall back to a junction, which needs no privileges."""
    try:
        os.symlink(destinazione, link, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            pytest.skip("symlink not allowed on this system")
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(destinazione)], capture_output=True)
        if r.returncode != 0:
            pytest.skip("neither symlink nor junction can be created here")


def test_resolve_collegamento_verso_il_plugin_rifiutato(monkeypatch, tmp_path):
    # A link outside the plugin that points inside it must not be a way around RF-16.
    link = tmp_path / "scorciatoia"
    _collegamento_a_cartella(link, PLUGIN)
    monkeypatch.setenv("LIMET2_HOME", str(link / "dati"))
    with pytest.raises(h.HomeError, match="RF-16"):
        h.resolve()


def test_resolve_accanto_al_plugin_ammesso(monkeypatch):
    # The dev home is a sibling of the plugin folder, not inside it.
    accanto = PLUGIN.parents[1] / ".dev-home"
    monkeypatch.setenv("LIMET2_HOME", str(accanto))
    assert h.resolve() == accanto


def test_bug_36_dotenv_ignorato(monkeypatch, tmp_path):
    cwd = tmp_path / "lavoro"
    cwd.mkdir()
    (cwd / ".env").write_text(f"LIMET2_HOME={tmp_path / 'altro'}\n", encoding="utf-8")
    monkeypatch.chdir(cwd)
    assert h.resolve() == tmp_path / "utente" / ".limet2-copilot"


def test_bug_16_home_fuori_dal_plugin(monkeypatch, tmp_path):
    prima = sorted(p.relative_to(PLUGIN).as_posix() for p in PLUGIN.rglob("*") if "__pycache__" not in p.parts)
    # With the default home and with an explicit one the state never lands in the plugin.
    assert PLUGIN not in h.resolve().parents
    monkeypatch.setenv("LIMET2_HOME", str(tmp_path / "stato"))
    assert PLUGIN not in h.resolve().parents
    dopo = sorted(p.relative_to(PLUGIN).as_posix() for p in PLUGIN.rglob("*") if "__pycache__" not in p.parts)
    assert dopo == prima
    assert h.PLUGIN_DIR == PLUGIN


LAYOUT = {
    "home": "",
    "config": "config.yaml",
    "secrets": "secrets.yaml",
    "projects": "projects.json",
    "setup_lock": "setup.lock",
    "venv": "venv",
    "venv_marker": "venv/.limet2-env.json",
    "qdrant": "qdrant",
    "qdrant_config": "qdrant/config.yaml",
    "qdrant_storage": "qdrant/storage",
    "qdrant_snapshots": "qdrant/snapshots",
    "qdrant_pid": "qdrant/qdrant.pid",
    "cache": "cache",
    "cache_manifests": "cache/manifests",
    "cache_graphify": "cache/graphify",
    "cache_hooks": "cache/hooks",
    "assets": "assets",
    "jobs": "jobs",
    "backups": "backups",
    "logs": "logs",
}


def test_paths_layout_completo(tmp_path):
    p = h.paths(tmp_path)
    assert set(vars(p)) == set(LAYOUT), "a layout entry was added or removed without updating the test"
    for campo, relativo in LAYOUT.items():
        assert getattr(p, campo) == tmp_path.joinpath(*relativo.split("/")), campo
    assert p.qdrant_version_dir("1.20.4") == tmp_path / "qdrant" / "1.20.4"


def test_paths_spazi_non_ascii(tmp_path):
    base = tmp_path / NOME_STRANO
    p = h.paths(base)
    assert p.config == base / "config.yaml"
    assert p.qdrant_pid == base / "qdrant" / "qdrant.pid"
    assert all(NOME_STRANO in str(valore) for valore in vars(p).values())


def test_ensure_dirs_crea_e_ripete(tmp_path):
    p = h.paths(tmp_path / NOME_STRANO)
    h.ensure_dirs(p)
    h.ensure_dirs(p)
    for nome in ("venv", "qdrant", "cache", "assets", "jobs", "backups", "logs"):
        assert (p.home / nome).is_dir(), nome
    assert not p.config.exists()
