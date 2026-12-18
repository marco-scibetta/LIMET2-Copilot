"""T45: compact test runner that records the outcome in the active cycle (U343…U358)."""

import os
import sys
from pathlib import Path

import pytest

from limet2 import cycle, runtests

PY = sys.executable
TABELLA = "# T\n\n| # | Titolo | Stato |\n| - | ------ | ----- |\n| T1 | Uno | pending |\n"


def _ciclo(root: Path, nome: str = "0001-x", mtime: float | None = None) -> Path:
    cartella = root / "limet" / "changes" / nome
    cartella.mkdir(parents=True, exist_ok=True)
    lista = cartella / "TASK_LIST.md"
    lista.write_text(TABELLA, encoding="utf-8")
    if mtime is not None:
        os.utime(lista, (mtime, mtime))
    return cartella


def _esegui(cwd: Path, *comando: str, timeout: float = 60.0) -> tuple[int, list[str]]:
    righe: list[str] = []
    codice = runtests.run_tests(cwd, list(comando), timeout, out=righe.append)
    return codice, righe


def _log_dir(root: Path) -> Path:
    return root / "limet" / ".test-logs"


def test_u343_ok_registra_esito_e_cancella_il_log(tmp_path):
    ciclo = _ciclo(tmp_path)
    codice, _ = _esegui(tmp_path, PY, "-c", "print('hello')")
    assert codice == 0
    assert cycle.last_test_outcome(ciclo) == "ok"
    assert list(_log_dir(tmp_path).iterdir()) == []


def test_u344_fail_propaga_il_codice_e_conserva_raw_log(tmp_path):
    ciclo = _ciclo(tmp_path)
    codice, _ = _esegui(tmp_path, PY, "-c", "print('boom'); raise SystemExit(3)")
    assert codice == 3
    assert cycle.last_test_outcome(ciclo) == "fail"
    assert "boom" in (_log_dir(tmp_path) / "raw.log").read_text(encoding="utf-8")
    assert [p.name for p in _log_dir(tmp_path).iterdir()] == ["raw.log"]


@pytest.mark.parametrize("righe", [59, 60, 61, 100])
def test_u345_coda_esattamente_60_righe(tmp_path, righe):
    ciclo = _ciclo(tmp_path)
    _esegui(tmp_path, PY, "-c", f"[print('riga-%03d' % n) for n in range(1, {righe} + 1)]; raise SystemExit(1)")
    doc = (ciclo / "TEST_EXECUTION.md").read_text(encoding="utf-8")
    assert f"riga-{righe:03d}" in doc
    assert f"riga-{max(1, righe - 59):03d}" in doc
    assert f"riga-{righe - 60:03d}" not in doc


def test_u346_comando_inesistente_e_127_con_esito_fail(tmp_path):
    ciclo = _ciclo(tmp_path)
    codice, righe = _esegui(tmp_path, "comando-che-non-esiste-limet")
    assert codice == 127
    assert cycle.last_test_outcome(ciclo) == "fail"
    assert "command not found" in righe[0]


def test_u347_nessuna_shell_argomenti_con_spazi_e_metacaratteri(tmp_path):
    _ciclo(tmp_path)
    verifica = "import sys; raise SystemExit(0 if sys.argv[1:] == ['a b', 'c&d', '; exit 9', '$HOME', '%PATH%'] else 1)"
    codice, _ = _esegui(tmp_path, PY, "-c", verifica, "a b", "c&d", "; exit 9", "$HOME", "%PATH%")
    assert codice == 0


def test_u348_senza_ciclo_esegue_stampa_e_non_scrive(tmp_path):
    progetto = tmp_path / "p"
    progetto.mkdir()
    codice, righe = _esegui(progetto, PY, "-c", "print('visibile'); raise SystemExit(4)")
    assert codice == 4
    assert any("No active cycle" in r for r in righe)
    assert any("visibile" in r for r in righe)
    assert list(progetto.iterdir()) == []


def test_u349_da_sottocartella_gira_dalla_radice_del_progetto(tmp_path):
    _ciclo(tmp_path)
    sotto = tmp_path / "src" / "pkg"
    sotto.mkdir(parents=True)
    codice, _ = _esegui(sotto, PY, "-c", "open('cwd.txt','w').write('x')")
    assert codice == 0
    assert (tmp_path / "cwd.txt").is_file() and not (sotto / "cwd.txt").exists()


def test_u350_percorso_con_spazi_e_accentati(tmp_path):
    radice = tmp_path / "proj è prova"
    ciclo = _ciclo(radice)
    codice, _ = _esegui(radice, PY, "-c", "print('è')")
    assert codice == 0 and cycle.last_test_outcome(ciclo) == "ok"


def test_u351_timeout_uccide_il_comando_e_registra_fail(tmp_path):
    ciclo = _ciclo(tmp_path)
    codice, righe = _esegui(tmp_path, PY, "-c", "import time; time.sleep(60)", timeout=0.5)
    assert codice == runtests.EXIT_TIMEOUT
    assert cycle.last_test_outcome(ciclo) == "fail"
    assert "timed out" in righe[0]


@pytest.mark.parametrize("argv", [[], ["--"], ["--timeout", "5"], ["--timeout", "0", "--", "x"]])
def test_u352_uso_errato_exit_2_e_nessuna_scrittura(tmp_path, argv):
    ciclo = _ciclo(tmp_path)
    assert runtests.main(argv, tmp_path) == 2
    assert not (ciclo / "TEST_EXECUTION.md").exists()


def test_u353_main_accetta_trattini_e_timeout(tmp_path):
    ciclo = _ciclo(tmp_path)
    assert runtests.main(["--timeout", "30", "--", PY, "-c", "raise SystemExit(7)"], tmp_path) == 7
    assert cycle.last_test_outcome(ciclo) == "fail"
    assert runtests.main(["--", PY, "-c", "pass"], tmp_path) == 0
    assert cycle.last_test_outcome(ciclo) == "ok"


def test_u354_esecuzioni_successive_si_accodano_e_vince_l_ultima(tmp_path):
    ciclo = _ciclo(tmp_path)
    _esegui(tmp_path, PY, "-c", "raise SystemExit(1)")
    _esegui(tmp_path, PY, "-c", "pass")
    doc = (ciclo / "TEST_EXECUTION.md").read_text(encoding="utf-8")
    assert doc.count("Test outcome: ") == 2
    assert cycle.last_test_outcome(ciclo) == "ok"


def test_u355_contenuto_esistente_e_fine_riga_crlf_preservati(tmp_path):
    ciclo = _ciclo(tmp_path)
    (ciclo / "TEST_EXECUTION.md").write_bytes(b"# Mio\r\n\r\nGia scritto\r\n")
    _esegui(tmp_path, PY, "-c", "pass")
    grezzo = (ciclo / "TEST_EXECUTION.md").read_bytes()
    assert grezzo.startswith(b"# Mio\r\n\r\nGia scritto\r\n")
    assert b"Test outcome: OK" in grezzo
    assert b"\n" not in grezzo.replace(b"\r\n", b"")


def test_u356_usa_il_ciclo_piu_recente(tmp_path):
    vecchio = _ciclo(tmp_path, "0001-vecchio", mtime=1_000_000)
    nuovo = _ciclo(tmp_path, "0002-nuovo", mtime=2_000_000)
    _esegui(tmp_path, PY, "-c", "pass")
    assert (nuovo / "TEST_EXECUTION.md").is_file()
    assert not (vecchio / "TEST_EXECUTION.md").exists()


def test_u357_il_comando_registrato_e_la_riga_esito_e_leggibile_da_status(tmp_path):
    ciclo = _ciclo(tmp_path)
    _esegui(tmp_path, PY, "-c", "pass")
    doc = (ciclo / "TEST_EXECUTION.md").read_text(encoding="utf-8")
    assert "Command: `" in doc and "-c pass" in doc
    from limet2 import status

    assert status.collect(tmp_path, tmp_path / "home")["cycles"][0]["test_outcome"] == "ok"


def test_u358_nessun_residuo_di_log_dopo_ok_ne_senza_ciclo(tmp_path):
    progetto = tmp_path / "p"
    progetto.mkdir()
    _esegui(progetto, PY, "-c", "pass")
    assert list(progetto.iterdir()) == []
