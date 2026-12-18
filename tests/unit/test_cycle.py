"""T32: cycle state — active TASK_LIST, task parsing, change-log section and safe writing (U193…U209)."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from limet2 import cycle
from limet2.cycle import Task

LIB = str(Path(cycle.__file__).resolve().parent.parent)

BASE = """# T

## Tabella task

| # | Titolo | Stato |
| - | ------ | ----- |
| T31 | Sonda | done (2026-12-18 12:00) |
| T32 | Ciclo | `in_progress` |
| T33 | Guardrail | pending |
| T34 | Runtime | blocked |

## Registro modifiche

| Task | Percorso | Tipo |
| ---- | -------- | ---- |
| T31 | `a.py` | created |

## Altro

fine
"""


def _ciclo(root: Path, nome: str, testo: str = BASE) -> Path:
    cartella = root / "limet" / "changes" / nome
    cartella.mkdir(parents=True, exist_ok=True)
    path = cartella / "TASK_LIST.md"
    path.write_bytes(testo.encode("utf-8"))
    return path


def test_task_list_attiva_piu_recente(tmp_path):
    vecchia = _ciclo(tmp_path, "0001-a")
    nuova = _ciclo(tmp_path, "0002-b")
    os.utime(vecchia, (1000, 1000))
    os.utime(nuova, (2000, 2000))
    assert cycle.find_active_task_list(tmp_path) == nuova
    os.utime(vecchia, (3000, 3000))
    assert cycle.find_active_task_list(tmp_path) == vecchia


def test_ripiego_limet_task_list(tmp_path):
    (tmp_path / "limet").mkdir()
    ripiego = tmp_path / "limet" / "TASK_LIST.md"
    ripiego.write_text(BASE, encoding="utf-8")
    assert cycle.find_active_task_list(tmp_path) == ripiego
    cambio = _ciclo(tmp_path, "0001-a")
    assert cycle.find_active_task_list(tmp_path) == cambio


def test_nessuna_task_list(tmp_path):
    assert cycle.find_active_task_list(tmp_path) is None
    (tmp_path / "limet" / "changes").mkdir(parents=True)
    assert cycle.find_active_task_list(tmp_path) is None


def test_parse_task_colonne_da_intestazione():
    testo = "| Stato | Titolo | # |\n| - | - | - |\n| pending | Uno | T1 |\n| done | Due | T2 |\n"
    assert cycle.parse_tasks(testo) == [Task("T1", "Uno", "pending"), Task("T2", "Due", "done")]


def test_stati_con_backtick():
    testo = "| # | Stato |\n| - | - |\n| T1 | `in_progress` |\n| T2 | in_progress |\n| T3 | **blocked** |\n| T4 | in progress |\n| T5 | boh |\n"
    stati = [t.status for t in cycle.parse_tasks(testo)]
    assert stati == ["in_progress", "in_progress", "blocked", "in_progress", "unknown"]


def test_task_id_con_prefisso_T():
    testo = "| # | Stato |\n| - | - |\n| T31 | done |\n| 32 | done |\n| t33 | done |\n"
    assert [t.id for t in cycle.parse_tasks(testo)] == ["T31", "T32", "T33"]


def test_task_aperti_escludono_done():
    tasks = cycle.parse_tasks(BASE)
    assert [t.id for t in cycle.open_tasks(tasks)] == ["T32", "T33", "T34"]
    assert cycle.in_progress_task(tasks).id == "T32"
    assert cycle.in_progress_task([t for t in tasks if t.id != "T32"]) is None


def test_parse_ignora_tabelle_senza_stato():
    assert cycle.parse_tasks("| a | b |\n| - | - |\n| 1 | 2 |\n") == []
    assert cycle.parse_tasks("") == []


def test_sezione_registro_italiana(tmp_path):
    path = _ciclo(tmp_path, "c")
    assert cycle.append_registry_row(path, "| T32 | `b.py` | modified |") == "written"
    righe = path.read_text(encoding="utf-8").splitlines()
    i = righe.index("| T32 | `b.py` | modified |")
    assert righe[i - 1] == "| T31 | `a.py` | created |"
    assert righe[i + 1] == ""  # still before the next section
    assert righe[i + 2] == "## Altro"


def test_sezione_registro_inglese(tmp_path):
    testo = BASE.replace("## Registro modifiche", "## CHANGE log")
    path = _ciclo(tmp_path, "c", testo)
    assert cycle.append_registry_row(path, "| T32 | `b.py` | modified |") == "written"
    assert "| T32 | `b.py` | modified |" in path.read_text(encoding="utf-8")


def test_sezione_assente(tmp_path):
    testo = BASE.replace("## Registro modifiche", "## Altra cosa")
    path = _ciclo(tmp_path, "c", testo)
    assert cycle.append_registry_row(path, "| x |") == "no_section"
    assert path.read_text(encoding="utf-8") == testo


def test_skip_if_riceve_le_righe_esistenti(tmp_path):
    path = _ciclo(tmp_path, "c")
    viste = []

    def skip(righe):
        viste.extend(righe)
        return True

    assert cycle.append_registry_row(path, "| T9 | x | y |", skip_if=skip) == "skipped"
    assert viste == [["T31", "`a.py`", "created"]]
    assert path.read_text(encoding="utf-8") == BASE


def test_sezione_registro_in_fondo_senza_tabella(tmp_path):
    path = _ciclo(tmp_path, "c", "## Change log\n\nnota\n")
    assert cycle.append_registry_row(path, "| riga |") == "written"
    assert path.read_text(encoding="utf-8") == "## Change log\n\nnota\n| riga |\n"


def test_scrittura_atomica_non_lascia_temporanei(tmp_path):
    path = _ciclo(tmp_path, "c")
    cycle.append_registry_row(path, "| T32 | `b.py` | modified |")
    resti = sorted(p.name for p in path.parent.iterdir())
    assert resti == ["TASK_LIST.md"]


def test_scrittura_interrotta_mantiene_originale(tmp_path, monkeypatch):
    path = _ciclo(tmp_path, "c")

    def boom(*a, **k):
        raise OSError("disco pieno")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        cycle.append_registry_row(path, "| T32 | `b.py` | modified |")
    monkeypatch.undo()
    assert path.read_text(encoding="utf-8") == BASE
    assert sorted(p.name for p in path.parent.iterdir()) == ["TASK_LIST.md"]


def test_preserva_fine_riga_crlf(tmp_path):
    path = _ciclo(tmp_path, "c", BASE.replace("\n", "\r\n"))
    cycle.append_registry_row(path, "| T32 | `b.py` | modified |")
    dati = path.read_bytes()
    assert b"| T32 | `b.py` | modified |\r\n" in dati
    assert dati.count(b"\n") == dati.count(b"\r\n")


def test_preserva_assenza_di_newline_finale(tmp_path):
    path = _ciclo(tmp_path, "c", BASE.rstrip("\n"))
    cycle.append_registry_row(path, "| T32 | `b.py` | modified |")
    assert not path.read_bytes().endswith(b"\n")


def test_lock_concorrente(tmp_path):
    path = _ciclo(tmp_path, "c")
    codice = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "from pathlib import Path; from limet2 import cycle;"
        "r = cycle.append_registry_row(Path(sys.argv[2]), '| ' + sys.argv[3] + ' |');"
        "sys.exit(0 if r == 'written' else 3)"
    )
    procs = [subprocess.Popen([sys.executable, "-c", codice, LIB, str(path), f"R{n}"]) for n in range(6)]
    assert [p.wait(timeout=60) for p in procs] == [0] * 6
    testo = path.read_text(encoding="utf-8")
    for n in range(6):
        assert testo.count(f"| R{n} |") == 1
    assert not (path.parent / cycle.LOCK_NAME).exists()


def test_lock_obsoleto_rimosso(tmp_path):
    path = _ciclo(tmp_path, "c")
    lock = path.parent / cycle.LOCK_NAME
    lock.write_text("1")
    vecchio = time.time() - 11
    os.utime(lock, (vecchio, vecchio))
    assert cycle.append_registry_row(path, "| T32 | b | c |") == "written"
    assert not lock.exists()


def test_lock_recente_blocca(tmp_path, monkeypatch):
    path = _ciclo(tmp_path, "c")
    (path.parent / cycle.LOCK_NAME).write_text("1")
    monkeypatch.setattr(cycle, "LOCK_TIMEOUT", 0.1)
    with pytest.raises(cycle.LockTimeout):
        with cycle.registry_lock(path.parent, timeout=0.1):
            pass
    assert path.read_text(encoding="utf-8") == BASE


def test_file_non_utf8(tmp_path):
    path = _ciclo(tmp_path, "c")
    dati = BASE.encode("latin-1") + "è".encode("latin-1")
    path.write_bytes(dati)
    assert cycle.append_registry_row(path, "| x |") == "unreadable"
    assert path.read_bytes() == dati


def test_file_troppo_grande(tmp_path):
    path = _ciclo(tmp_path, "c")
    dati = BASE.encode("utf-8") + b"x" * (cycle.MAX_BYTES + 1)
    path.write_bytes(dati)
    assert cycle.append_registry_row(path, "| x |") == "unreadable"
    assert path.stat().st_size == len(dati)


def test_file_mancante(tmp_path):
    assert cycle.append_registry_row(tmp_path / "TASK_LIST.md", "| x |") == "unreadable"
