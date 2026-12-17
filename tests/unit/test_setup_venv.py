"""U28: setup S3 (uv sync) and S4 (Graphify check, environment marker), ST-06. A fake runner replaces uv and the venv."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from limet2 import home as home_mod

PLUGIN = Path(home_mod.PLUGIN_DIR)
SETUP = PLUGIN / "scripts" / "setup.py"


@pytest.fixture(scope="module")
def st():
    spec = importlib.util.spec_from_file_location("limet2_setup_venv_under_test", SETUP)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop(spec.name, None)


@pytest.fixture(autouse=True)
def solo_passi_venv(st, monkeypatch):
    # These tests cover S1-S4; S5 has its own file.
    monkeypatch.setattr(st, "PASSI", st.PASSI[:4])


@pytest.fixture(autouse=True)
def senza_variabili(monkeypatch):
    for nome in list(os.environ):
        if nome.startswith(("LIMET2_", "QDRANT__")):
            monkeypatch.delenv(nome)


@pytest.fixture
def home(tmp_path) -> Path:
    return tmp_path / "dati l2c è"


class Finto:
    """Fake uv and venv: ``uv sync`` creates the venv files, venv python answers the two probes."""

    def __init__(self, st, *, sync=0, graphify="0.9.32", python="3.12.8", mcp=True, stderr="rete assente"):
        self.st, self.sync, self.graphify, self.python = st, sync, graphify, python
        self.mcp, self.stderr = mcp, stderr
        self.chiamate: list[tuple[list[str], object, dict]] = []

    def __call__(self, cmd, env=None, **opzioni):
        self.chiamate.append((list(cmd), env, opzioni))
        if cmd[0] == "uv" and cmd[1] == "sync":
            if self.sync != 0:
                return self.st.Risultato(self.sync, "", self.stderr)
            venv = Path(env["UV_PROJECT_ENVIRONMENT"]) / "Scripts"
            venv.mkdir(parents=True, exist_ok=True)
            (venv / "python.exe").write_bytes(b"")
            if self.mcp:
                (venv / "graphify-mcp.exe").write_bytes(b"")
            return self.st.Risultato(0)
        if cmd[0] == "uv":
            return self.st.Risultato(0, "uv 0.9.5 (abcdef 2025-01-01)")
        if cmd[0] in ("git", "copilot"):
            return self.st.Risultato(0, "1.0.127")
        if cmd[0].endswith("python.exe"):
            if "graphifyy" in cmd[2]:
                if self.graphify is None:
                    return self.st.Risultato(1, "0.9.32\n", "PackageNotFoundError")
                return self.st.Risultato(0, self.graphify + "\n")
            if self.python is None:
                return self.st.Risultato(1, "3.12.8\n", "errore")
            return self.st.Risultato(0, self.python + "\n")
        raise AssertionError(f"comando inatteso: {cmd}")

    def sonde(self):
        return [c for c in self.chiamate if "-c" in c[0]]

    def di(self, programma):
        return [c for c in self.chiamate if c[0][0] == programma]

    def sync_chiamate(self):
        return [c for c in self.chiamate if c[0][:2] == ["uv", "sync"]]


def lancia(st, home, run, *argv):
    return st.main(
        list(argv),
        home=home,
        run=run,
        port_free=lambda porta: True,
        pid_alive=lambda pid: False,
        system="Windows",
        machine="AMD64",
    )


def marcatore(home) -> dict:
    return json.loads((home / "venv" / ".limet2-env.json").read_text(encoding="utf-8"))


def test_marcatore_contenuto(st, home, capsys):
    run = Finto(st)
    assert lancia(st, home, run) == 0
    versione = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))["version"]
    assert marcatore(home) == {
        "uv_lock_sha256": hashlib.sha256((PLUGIN / "uv.lock").read_bytes()).hexdigest(),
        "plugin_version": versione,
        "python": "3.12.8",
        "graphify": "0.9.32",
    }
    (cmd, env, opzioni), = run.sync_chiamate()
    assert cmd == [
        "uv", "sync", "--project", str(PLUGIN), "--frozen", "--no-dev", "--no-install-project",
        "--managed-python", "--python", "3.12",
    ]  # fmt: skip
    assert env["UV_PROJECT_ENVIRONMENT"] == str(home / "venv")
    assert opzioni["timeout"] >= 600
    fuori = capsys.readouterr().out
    assert "[S3] OK" in fuori and "nulla da fare" not in fuori


def test_secondo_avvio_nulla_da_fare(st, home, capsys):
    run = Finto(st)
    assert lancia(st, home, run) == 0
    prima = (home / "venv" / ".limet2-env.json").stat().st_mtime_ns
    capsys.readouterr()
    assert lancia(st, home, run) == 0
    fuori = capsys.readouterr().out
    assert "nulla da fare" in fuori and "[S3] OK" in fuori and "[S4] OK" in fuori
    assert len(run.sync_chiamate()) == 1
    assert (home / "venv" / ".limet2-env.json").stat().st_mtime_ns == prima


def test_marcatore_riscritto_solo_se_cambia(st, home, monkeypatch, tmp_path):
    run = Finto(st)
    assert lancia(st, home, run) == 0
    file = home / "venv" / ".limet2-env.json"
    scritture = []
    originale = st.fsutil.atomic_write_text
    monkeypatch.setattr(st.fsutil, "atomic_write_text", lambda *a, **k: (scritture.append(a), originale(*a, **k)))
    assert lancia(st, home, run) == 0
    assert scritture == []
    file.write_text(json.dumps({**marcatore(home), "plugin_version": "0.0.1"}), encoding="utf-8")
    assert lancia(st, home, run) == 0
    assert len(scritture) == 1 and marcatore(home)["plugin_version"] != "0.0.1"
    assert len(run.sync_chiamate()) == 1  # same lock: no new uv sync


def test_lock_cambiato_riesegue_sync(st, home):
    run = Finto(st)
    assert lancia(st, home, run) == 0
    file = home / "venv" / ".limet2-env.json"
    file.write_text(json.dumps({**marcatore(home), "uv_lock_sha256": "0" * 64}), encoding="utf-8")
    assert lancia(st, home, run) == 0
    assert len(run.sync_chiamate()) == 2
    assert marcatore(home)["uv_lock_sha256"] != "0" * 64


def test_graphify_versione_errata(st, home, capsys):
    run = Finto(st, graphify="0.9.31")
    assert lancia(st, home, run) == 1
    fuori = capsys.readouterr().out
    assert "[S4] ERRORE" in fuori and "0.9.31" in fuori and "0.9.32" in fuori and "--repair" in fuori
    assert not (home / "venv" / ".limet2-env.json").exists()


def test_graphify_mcp_assente(st, home, capsys):
    assert lancia(st, home, Finto(st, mcp=False)) == 1
    fuori = capsys.readouterr().out
    assert "graphify-mcp non trovato" in fuori and "--repair" in fuori
    assert not (home / "venv" / ".limet2-env.json").exists()


def test_bug_36_graphify_nel_path_ignorato(st, home, tmp_path, monkeypatch):
    finto = tmp_path / "finto"
    finto.mkdir()
    (finto / ("graphify.exe" if os.name == "nt" else "graphify")).write_bytes(b"")
    monkeypatch.setenv("PATH", str(finto) + os.pathsep + os.environ.get("PATH", ""))
    run = Finto(st)
    assert lancia(st, home, run) == 0
    assert run.di("graphify") == [] and run.di("graphify-mcp") == []
    sonde = [c[0][0] for c in run.chiamate if "-c" in c[0]]
    assert sonde == [str(home / "venv" / "Scripts" / "python.exe")] * 2


def test_sync_fallito_nessun_marcatore(st, home, capsys):
    run = Finto(st, sync=2, stderr="error: failed to fetch https://pypi.org/simple/x")
    assert lancia(st, home, run) == 1
    fuori = capsys.readouterr().out
    assert "[S3] ERRORE" in fuori and "failed to fetch" in fuori and "proxy" in fuori
    assert "[S4] SALTATO" in fuori
    assert not (home / "venv" / ".limet2-env.json").exists()
    run.sync = 0  # the network is back: a new run completes S3 and S4
    assert lancia(st, home, run) == 0
    assert marcatore(home)["graphify"] == "0.9.32"


def test_uv_non_installato_nel_sync(st, home, capsys):
    run = Finto(st, sync=127, stderr="programma non trovato: uv")
    assert lancia(st, home, run) == 1
    assert "programma non trovato: uv" in capsys.readouterr().out


def test_check_non_scrive_nulla(st, home, capsys):
    run = Finto(st)
    assert lancia(st, home, run, "--check") == 0
    fuori = capsys.readouterr().out
    assert "[S3] DA FARE" in fuori and "[S4] DA FARE" in fuori
    assert run.sync_chiamate() == [] and run.sonde() == [] and not home.exists()


def test_sync_fallito_mostra_solo_la_coda(st, home, capsys):
    righe = "\n".join(f"riga {n}" for n in range(1, 41))
    assert lancia(st, home, Finto(st, sync=1, stderr=righe)) == 1
    fuori = capsys.readouterr().out
    assert "riga 40" in fuori and "riga 29" in fuori and "riga 28" not in fuori


def test_graphify_non_installato(st, home, capsys):
    assert lancia(st, home, Finto(st, graphify=None)) == 1
    fuori = capsys.readouterr().out
    assert "trovato: assente" in fuori and "--repair" in fuori


def test_python_del_venv_illeggibile(st, home, capsys):
    for python in ("", None):  # empty answer, then a failed probe
        assert lancia(st, home, Finto(st, python=python)) == 1
        assert "[S4] ERRORE" in capsys.readouterr().out
        assert not (home / "venv" / ".limet2-env.json").exists()


def test_marcatore_termina_con_a_capo(st, home):
    assert lancia(st, home, Finto(st)) == 0
    assert (home / "venv" / ".limet2-env.json").read_text(encoding="utf-8").endswith("\n")


def test_marcatore_senza_python_nel_venv_rifa_il_sync(st, home):
    run = Finto(st)
    assert lancia(st, home, run) == 0
    (home / "venv" / "Scripts" / "python.exe").unlink()
    assert lancia(st, home, run) == 0
    assert len(run.sync_chiamate()) == 2


def test_prerequisiti_falliti_saltano_ambiente(st, home, capsys):
    run = Finto(st)
    assert st.main([], home=home, run=run, port_free=lambda p: False, pid_alive=lambda p: False,
                   system="Windows", machine="AMD64") == 1  # fmt: skip
    fuori = capsys.readouterr().out
    assert "[S1] ERRORE" in fuori and "[S3] SALTATO" in fuori and "[S4] SALTATO" in fuori
    assert run.sync_chiamate() == []


def test_versione_del_plugin_dal_manifesto(st, home, tmp_path):
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    (plugin / "plugin.json").write_text(json.dumps({"version": "9.9.9"}), encoding="utf-8")
    (plugin / "uv.lock").write_bytes(b"lock di prova")
    shutil.copy(PLUGIN / "qdrant.lock", plugin / "qdrant.lock")
    run = Finto(st)
    assert st.main([], home=home, run=run, port_free=lambda p: True, pid_alive=lambda p: False,
                   system="Windows", machine="AMD64", plugin_dir=plugin) == 0  # fmt: skip
    assert marcatore(home)["plugin_version"] == "9.9.9"
    assert marcatore(home)["uv_lock_sha256"] == hashlib.sha256(b"lock di prova").hexdigest()
    assert run.sync_chiamate()[0][0][3] == str(plugin)


def test_check_con_venv_pronto_non_scrive(st, home, capsys):
    run = Finto(st)
    assert lancia(st, home, run) == 0
    file = home / "venv" / ".limet2-env.json"
    file.unlink()
    capsys.readouterr()
    assert lancia(st, home, run, "--check") == 0
    fuori = capsys.readouterr().out
    assert "[S3] DA FARE" in fuori and "[S4] DA FARE" in fuori
    assert not file.exists() and len(run.sync_chiamate()) == 1


def test_versione_graphify_allineata_a_pyproject(st):
    assert f"graphifyy[mcp]=={st.GRAPHIFY_VERSIONE}" in (PLUGIN / "pyproject.toml").read_text(encoding="utf-8")


def test_percorsi_venv_per_sistema(st, home):
    ctx = st.Ctx(paths=home_mod.paths(home), opts=st.Opzioni(), log=st.Log(), system="Linux")
    assert st.python_venv(ctx) == home / "venv" / "bin" / "python"
    assert st.graphify_mcp_venv(ctx) == home / "venv" / "bin" / "graphify-mcp"
    ctx = st.Ctx(paths=home_mod.paths(home), opts=st.Opzioni(), log=st.Log(), system="Windows")
    assert st.python_venv(ctx) == home / "venv" / "Scripts" / "python.exe"
    assert st.graphify_mcp_venv(ctx) == home / "venv" / "Scripts" / "graphify-mcp.exe"
