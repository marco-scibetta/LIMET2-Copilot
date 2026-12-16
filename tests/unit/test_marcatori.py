"""Marker and --strict-markers tests (AC-03), and the CI rule that a missing required service fails (AC-01)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import amb02

RADICE = Path(__file__).resolve().parents[2]
PYTEST_INI = RADICE / "pytest.ini"
MARCATORI = ["qdrant", "postgres", "ollama", "copilot", "slow"]


def _lancia(cartella: Path, sorgente: str, *extra: str) -> subprocess.CompletedProcess:
    shutil.copy(PYTEST_INI, cartella / "pytest.ini")
    (cartella / "test_prova.py").write_text(sorgente, encoding="utf-8")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", *extra, "test_prova.py"],
        cwd=cartella,
        capture_output=True,
        text=True,
        env=env,
    )


def test_marcatori_registrati(tmp_path):
    sorgente = "import pytest\n" + "".join(
        f"\n@pytest.mark.{m}\ndef test_{m}():\n    pass\n" for m in MARCATORI
    )
    # Unknown-marker warnings become errors, so this fails even without --strict-markers.
    r = _lancia(tmp_path, sorgente, "-W", "error::pytest.PytestUnknownMarkWarning")
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"{len(MARCATORI)} passed" in r.stdout


def test_strict_markers(tmp_path):
    sorgente = "import pytest\n\n@pytest.mark.qdrnt\ndef test_x():\n    pass\n"
    r = _lancia(tmp_path, sorgente)
    assert r.returncode != 0
    assert "qdrnt" in r.stdout + r.stderr


PORTA_CHIUSA = {"LIMET2_TEST_QDRANT_URL": "http://127.0.0.1:9", "LIMET2_TEST_OLLAMA_URL": "http://127.0.0.1:9"}
SORGENTE_SERVIZI = (
    "import pytest\n\n"
    "@pytest.mark.qdrant\ndef test_q():\n    pass\n\n"
    "@pytest.mark.ollama\ndef test_o():\n    pass\n"
)


def test_ci_salto_diventa_errore(tmp_path):
    ci = amb02.lancia_pytest_isolato(tmp_path, SORGENTE_SERVIZI, {**PORTA_CHIUSA, "LIMET2_CI": "1"})
    uscita = ci.stdout + ci.stderr
    assert ci.returncode != 0, uscita
    assert "1 error" in uscita and "1 skipped" in uscita
    assert "servizio obbligatorio assente (qdrant)" in uscita


def test_ci_test_senza_marcatore_non_controlla_i_servizi(tmp_path):
    sorgente = "def test_x():\n    pass\n"
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {**PORTA_CHIUSA, "LIMET2_CI": "1"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1 passed" in r.stdout


def test_ci_postgres_assente_e_errore(tmp_path):
    sorgente = "import pytest\n\n@pytest.mark.postgres\ndef test_p():\n    pass\n"
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {"LIMET2_CI": "1"})
    uscita = r.stdout + r.stderr
    assert r.returncode != 0, uscita
    assert "servizio obbligatorio assente (postgres)" in uscita


def test_ci_copilot_assente_resta_un_salto(tmp_path):
    sorgente = "import pytest\n\n@pytest.mark.copilot\ndef test_c():\n    pass\n"
    r = amb02.lancia_pytest_isolato(tmp_path, sorgente, {"LIMET2_CI": "1", "PATH": str(tmp_path)})
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1 skipped" in r.stdout


def test_ci_zero_non_e_ci(tmp_path):
    r = amb02.lancia_pytest_isolato(tmp_path, SORGENTE_SERVIZI, {**PORTA_CHIUSA, "LIMET2_CI": "0"})
    assert r.returncode == 0, r.stdout + r.stderr
    assert "2 skipped" in r.stdout


def test_il_sottoprocesso_non_eredita_le_variabili_limet2(tmp_path, monkeypatch):
    monkeypatch.setenv("LIMET2_CI", "1")
    r = amb02.lancia_pytest_isolato(tmp_path, SORGENTE_SERVIZI, PORTA_CHIUSA)
    assert r.returncode == 0, r.stdout + r.stderr


def test_senza_ci_il_servizio_assente_salta(tmp_path):
    r = amb02.lancia_pytest_isolato(tmp_path, SORGENTE_SERVIZI, PORTA_CHIUSA, "-rs")
    uscita = r.stdout + r.stderr
    assert r.returncode == 0, uscita
    assert "2 skipped" in uscita
    assert "Qdrant non raggiungibile" in uscita
