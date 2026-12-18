"""T44: read-only cycle status and next-command recommendation (U326…U342)."""

import os
from pathlib import Path

import pytest

from limet2 import cycle, status
from limet2.hooks import changelog


def _tabella(stati: list[str]) -> str:
    righe = "\n".join(f"| T{n} | Titolo {n} | {s} |" for n, s in enumerate(stati, start=1))
    return f"# T\n\n| # | Titolo | Stato |\n| - | ------ | ----- |\n{righe}\n\n## Registro modifiche\n\n| Task | Percorso |\n| - | - |\n"


def _ciclo(root: Path, nome: str, stati: list[str], esito: str | None = None, mtime: float | None = None) -> Path:
    cartella = root / "limet" / "changes" / nome
    cartella.mkdir(parents=True, exist_ok=True)
    lista = cartella / "TASK_LIST.md"
    lista.write_text(_tabella(stati), encoding="utf-8")
    if esito is not None:
        (cartella / "TEST_EXECUTION.md").write_text(esito, encoding="utf-8")
    if mtime is not None:
        os.utime(lista, (mtime, mtime))
    return lista


def _raccomandazione(tmp_path, stati, esito=None):
    _ciclo(tmp_path, "0001-x", stati, esito)
    return status.collect(tmp_path, tmp_path / "home")["recommendation"]


def test_u326_nessun_ciclo_consiglia_limet_new(tmp_path):
    s = status.collect(tmp_path, tmp_path / "home")
    assert s["cycles"] == [] and s["latest"] is None
    assert s["recommendation"]["command"] == "limet-new"
    assert "No active cycle" in status.render(s)


def test_u327_conteggio_fatti_su_totali_esatto(tmp_path):
    _ciclo(tmp_path, "0001-x", ["done (2026-12-18 10:00)", "done", "in_progress", "pending", "blocked"])
    info = status.collect(tmp_path, tmp_path / "home")["cycles"][0]
    assert (info["done"], info["total"]) == (2, 5)
    assert "tasks 2/5 done" in status.render(status.collect(tmp_path, tmp_path / "home"))


def test_u328_task_in_corso_riportato_e_consigliato(tmp_path):
    _ciclo(tmp_path, "0001-x", ["done", "`in_progress`", "pending"])
    s = status.collect(tmp_path, tmp_path / "home")
    assert s["cycles"][0]["in_progress"] == {"id": "T2", "title": "Titolo 2"}
    assert s["recommendation"] == {"action": "continue", "command": "limet-task T2", "task": "T2"}


def test_u329_primo_pending_consigliato_se_nessun_in_corso(tmp_path):
    r = _raccomandazione(tmp_path, ["done", "pending", "pending"])
    assert r == {"action": "start", "command": "limet-task T2", "task": "T2"}


def test_u330_tutti_done_senza_esito_consiglia_test(tmp_path):
    assert _raccomandazione(tmp_path, ["done", "done"])["command"] == "limet-test"


def test_u331_tutti_done_con_esito_ok_consiglia_archive(tmp_path):
    esito = "Test outcome: OK 2026-12-18 10:00\n"
    assert _raccomandazione(tmp_path, ["done", "done"], esito)["command"] == "limet-archive"


def test_u332_tutti_done_con_ultimo_esito_fail_consiglia_test(tmp_path):
    esito = "Test outcome: OK 2026-12-18 09:00\nTest outcome: FAIL 2026-12-18 10:00\n"
    assert _raccomandazione(tmp_path, ["done"], esito)["command"] == "limet-test"


def test_u333_ultimo_esito_vince_su_fail_precedente(tmp_path):
    esito = "Test outcome: FAIL 2026-12-18 09:00\nTest outcome: OK 2026-12-18 10:00\n"
    assert _raccomandazione(tmp_path, ["done"], esito)["command"] == "limet-archive"


def test_u334_esito_ignora_righe_senza_etichetta(tmp_path):
    cartella = _ciclo(tmp_path, "0001-x", ["done"], "Notes: the run was OK\nTotal OK 5\n").parent
    assert cycle.last_test_outcome(cartella) is None


def test_u335_solo_bloccati_non_consiglia_un_comando(tmp_path):
    r = _raccomandazione(tmp_path, ["done", "blocked"])
    assert r["action"] == "unblock" and r["command"] is None


def test_u336_pending_ha_precedenza_su_bloccato(tmp_path):
    assert _raccomandazione(tmp_path, ["blocked", "pending"])["command"] == "limet-task T2"


@pytest.mark.parametrize("stati", [[], ["done", "boh"]])
def test_u337_task_list_vuota_o_con_stato_sconosciuto(tmp_path, stati):
    r = _raccomandazione(tmp_path, stati)
    assert r["action"] == "fix_task_list" and r["command"] is None


def test_u338_task_list_senza_tabella_non_solleva(tmp_path):
    cartella = tmp_path / "limet" / "changes" / "0001-x"
    cartella.mkdir(parents=True)
    (cartella / "TASK_LIST.md").write_text("niente tabella\n", encoding="utf-8")
    s = status.collect(tmp_path, tmp_path / "home")
    assert s["cycles"][0]["total"] == 0 and s["recommendation"]["action"] == "fix_task_list"
    assert "fix the TASK_LIST" in status.render(s)


def test_u339_piu_cicli_elencati_e_piu_recente_indicato(tmp_path):
    _ciclo(tmp_path, "0001-vecchio", ["done"], mtime=1_000_000)
    _ciclo(tmp_path, "0002-nuovo", ["pending"], mtime=2_000_000)
    s = status.collect(tmp_path, tmp_path / "home")
    assert [c["id"] for c in s["cycles"]] == ["0002-nuovo", "0001-vecchio"]
    assert s["latest"] == "0002-nuovo"
    assert s["recommendation"]["command"] == "limet-task T1"
    testo = status.render(s)
    assert "0001-vecchio" in testo and "0002-nuovo (latest)" in testo


def test_u340_documenti_presenti_elencati(tmp_path):
    lista = _ciclo(tmp_path, "0001-x", ["pending"])
    (lista.parent / "TEST_PLAN.md").write_text("x", encoding="utf-8")
    (lista.parent / "note.txt").write_text("x", encoding="utf-8")
    assert status.collect(tmp_path, tmp_path / "home")["cycles"][0]["documents"] == ["TASK_LIST.md", "TEST_PLAN.md"]


def test_u341_coda_changelog_conta_solo_il_progetto(tmp_path):
    root, altro, home = tmp_path / "p", tmp_path / "altro", tmp_path / "home"
    _ciclo(root, "0001-x", ["pending"])
    assert changelog.enqueue(home, root, "a.py", "created", "T1")
    assert changelog.enqueue(home, root, "b.py", "created", "T1")
    assert changelog.enqueue(home, altro, "c.py", "created", "T1")
    s = status.collect(root, home)
    assert s["queued_rows"] == 2
    assert "waiting in the queue: 2" in status.render(s)
    assert status.collect(root, tmp_path / "vuoto")["queued_rows"] == 0


def test_u342_sola_lettura_nessun_file_creato_o_modificato(tmp_path):
    root, home = tmp_path / "p", tmp_path / "home"
    _ciclo(root, "0001-x", ["done", "pending"], "Test outcome: OK\n")
    changelog.enqueue(home, root, "a.py", "created", "T1")

    def istantanea():
        return {p: (p.stat().st_mtime_ns, p.read_bytes()) for base in (root, home) for p in base.rglob("*") if p.is_file()}

    prima = istantanea()
    status.render(status.collect(root, home))
    assert istantanea() == prima
