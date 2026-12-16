"""Marker and --strict-markers tests (AC-03). T14 adds test_ci_salto_diventa_errore."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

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
