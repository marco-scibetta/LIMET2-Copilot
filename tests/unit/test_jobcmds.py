"""Tests of the long commands run as dashboard jobs (0005 T63; DB-03, DB-05, DB-06)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from limet2 import cli, graph, home as home_mod, jobcmds, registry
from test_cerebro_cli import Ambiente, amb, corpo  # noqa: F401  (the fixture is used by name)


@pytest.fixture
def job_dir(tmp_path, monkeypatch):
    folder = tmp_path / "job"
    folder.mkdir()
    monkeypatch.setenv("LIMET2_JOB_DIR", str(folder))
    return folder


def progress(folder: Path) -> dict:
    return json.loads((folder / "progress.json").read_text(encoding="utf-8"))


def run(amb, *argv: str) -> int:
    return jobcmds.main(list(argv), amb.tmp, ensure=amb.avvio)


def test_u497_reindex_scrive_fase_e_avanzamento_n_su_totale(amb, job_dir):
    amb.progetto("p", n=3)
    assert run(amb, "reindex", "p") == 0
    assert progress(job_dir) == {"phase": "file", "n": 1, "total": 1}


def test_u498_reindex_incrementale_riusa_force_rifà_clean_pota(amb, capsys):
    root = amb.progetto("p", n=3)
    assert run(amb, "reindex", "p") == 0
    capsys.readouterr()
    assert run(amb, "reindex", "p") == 0
    assert "chunk nuovi 0" in capsys.readouterr().out
    assert run(amb, "reindex", "p", "--mode", "force") == 0
    assert "chunk nuovi 3" in capsys.readouterr().out
    (root / "docs" / "a.md").unlink()
    (root / "docs" / "b.md").write_text(corpo(1, "b"), encoding="utf-8")
    assert run(amb, "reindex", "p", "--mode", "clean") == 0
    assert "cancellati 3" in capsys.readouterr().out


def test_u499_progetto_sconosciuto_e_modo_non_valido_sono_errori_d_uso(amb, capsys):
    amb.progetto("p")
    assert run(amb, "reindex", "nope") == 2
    assert "nope" in capsys.readouterr().err
    assert run(amb, "reindex", "p", "--mode", "boh") == 2
    assert run(amb, "graphify", "nope") == 2
    assert run(amb, "reindex", "--project", "p") == 0


def test_u500_ollama_spento_esce_con_3_senza_indicizzare(amb, capsys):
    amb.progetto("p")
    amb.scrivi_config("http://127.0.0.1:9")
    assert run(amb, "reindex", "p") == 3
    assert "Ollama" in capsys.readouterr().err


def test_u501_errore_di_embedding_esce_con_1(amb, capsys):
    amb.progetto("p")
    amb.ollama.inject_embed(500, times=50)
    assert run(amb, "reindex", "p") == 1


def test_u502_senza_job_stesso_esito_e_nessun_progress_file(amb, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("LIMET2_JOB_DIR", raising=False)
    amb.progetto("p")
    assert run(amb, "reindex", "p") == 0
    assert "@@progress" in capsys.readouterr().out
    assert not list(tmp_path.rglob("progress.json"))


def test_u503_i_comandi_sono_raggiungibili_da_limet_py(amb, capsys):
    amb.progetto("p")
    assert {"init", "reindex", "graphify", "ollama-pull"} <= set(cli.VENV_COMMANDS) <= set(cli.HANDLERS)
    assert cli.HANDLERS["reindex"](["p", "--mode", "boh"], amb.tmp) == 2


def test_u504_ollama_pull_riporta_il_progresso_del_download(amb, job_dir, capsys):
    assert jobcmds.ollama_pull(amb.home, "mio-modello") == 0
    assert progress(job_dir) == {"phase": "success", "n": None, "total": None}
    out = capsys.readouterr().out
    assert "pulling mio-modello" in out and "n=100 total=100" in out
    assert "n=50 total=100" in out


def test_u505_ollama_pull_senza_server_esce_con_3(amb, capsys):
    amb.scrivi_config("http://127.0.0.1:9")
    assert run(amb, "ollama-pull") == 3
    assert "Ollama non risponde" in capsys.readouterr().err


def _finto_graphify(amb, monkeypatch):
    binary = jobcmds.graphify_binary(amb.home)
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_bytes(b"")
    monkeypatch.setattr(graph, "environment_version", lambda home: "9.9.9")
    seen = {}

    def runner(cmd, **kw):
        seen["cmd"], seen["cwd"] = cmd, kw["cwd"]
        return subprocess.CompletedProcess(cmd, seen.get("code", 0), "fatto\n")

    return runner, seen


def test_u506_graphify_lancia_update_nella_root_e_scrive_il_marcatore(amb, monkeypatch):
    root = amb.progetto("p")
    runner, seen = _finto_graphify(amb, monkeypatch)
    assert jobcmds.run_graphify(amb.home, "p", runner=runner) == 0
    assert seen["cmd"][1:] == ["update", str(root)] and seen["cwd"] == root
    assert graph.read_marker(amb.home, "p")["graphify"] == "9.9.9"


def test_u507_graphify_errori_binario_assente_e_codice_non_zero(amb, monkeypatch):
    amb.progetto("p")
    with pytest.raises(jobcmds.cc.CliError) as e:
        jobcmds.run_graphify(amb.home, "p")
    assert e.value.code == 3
    runner, seen = _finto_graphify(amb, monkeypatch)
    seen["code"] = 7
    with pytest.raises(jobcmds.cc.CliError) as e:
        jobcmds.run_graphify(amb.home, "p", runner=runner)
    assert e.value.code == 1 and graph.read_marker(amb.home, "p") is None


def test_u508_init_registra_scrive_istruzioni_e_indicizza(amb, job_dir, capsys):
    root = amb.tmp / "nuovo"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "a.md").write_text(corpo(3, "p"), encoding="utf-8")
    assert run(amb, "init", "Nuovo", "--root", str(root), "--analyze") == 0
    assert registry.load(amb.home)["nuovo"]["analyze"] is True
    assert (root / ".github" / "copilot-instructions.md").is_file()
    assert progress(job_dir)["phase"] == "completato"
    assert "1 file" in capsys.readouterr().out 


def test_u508b_init_duplicato_e_root_inesistente_sono_errori_d_uso(amb, capsys):
    amb.progetto("p")
    assert run(amb, "init", "p", "--root", str(amb.tmp / "root_p")) == 2
    assert run(amb, "init", "x", "--root", str(amb.tmp / "non-esiste")) == 2
