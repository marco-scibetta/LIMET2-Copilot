"""Tests of the cycle skills (CL-06; T53, U428…U441)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from limet2 import cycle
from limet2.instructions import RULES

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "limet2-copilot"
SKILLS = PLUGIN / "skills"
NAMES = ["limet-new", "limet-task", "limet-test", "limet-bug", "limet-archive"]
COMMAND = 'uv run --no-project --quiet --python 3.12 "<plugin>/scripts/limet.py"'
R1 = dict(RULES)["R1"]


def read(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")


def frontmatter(text: str) -> dict:
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "no frontmatter"
    return dict(line.split(": ", 1) for line in match.group(1).splitlines())


def command_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if "limet.py" in line]


def test_u428_le_cinque_skill_esistono_nella_cartella_scoperta():
    for name in NAMES:
        assert (SKILLS / name / "SKILL.md").is_file(), name


@pytest.mark.parametrize("name", NAMES)
def test_u429_frontmatter_con_nome_uguale_alla_cartella_e_descrizione_con_quando_usarla(name):
    meta = frontmatter(read(name))
    assert meta["name"] == name
    assert re.search(r"\bUse when\b", meta["description"])


@pytest.mark.parametrize("name", NAMES)
def test_u430_nessuna_skill_del_ciclo_limita_gli_strumenti_o_disattiva_il_modello(name):
    meta = frontmatter(read(name))
    assert "allowed-tools" not in meta
    assert "disable-model-invocation" not in meta


@pytest.mark.parametrize("name", NAMES)
def test_u431_i_comandi_usano_la_forma_di_cl_01_6(name):
    lines = command_lines(read(name))
    assert lines
    assert all(COMMAND in line for line in lines)


@pytest.mark.parametrize("name", NAMES)
def test_u432_nessun_percorso_relativo_alla_cartella_corrente(name):
    text = read(name)
    assert not re.search(r"(?<!<plugin>/)scripts/limet\.py", text)
    assert not re.search(r"(?<![\w/<])\.{1,2}[\\/]", text)


@pytest.mark.parametrize("name", NAMES)
def test_u433_agenti_e_skill_citati_con_il_nome_qualificato(name):
    text = read(name)
    assert not re.search(r"(?<!limet2-copilot:)\blimet-(writer|gate|analyzer)\b", text)
    assert not re.search(r"(?<!limet2-copilot:)(?<![\w-])/limet-", text)


def test_u434_limet_task_riporta_r1_alla_lettera_e_si_ferma_dopo_il_brief():
    text = read("limet-task")
    assert R1 in text
    assert text.index(R1) < text.index("Implement only what the brief says")
    assert "Stop after the brief" in text


def test_u435_limet_task_non_chiude_senza_gate_pass_e_annota_data_e_ora():
    text = read("limet-task")
    assert "limet2-copilot:limet-gate" in text and "task" in text
    assert "VERDICT: pass" in text and "VERDICT: fail" in text
    assert "`YYYY-MM-DD HH:MM`" in text
    assert text.index("limet2-copilot:limet-gate") < text.index("VERDICT: pass") < text.index("set the task to `done`")


def test_u436_limet_new_aggiunge_la_cartella_dei_log_al_gitignore_solo_se_manca():
    text = read("limet-new")
    assert "`limet/.test-logs/`" in text and ".gitignore" in text and "only if missing" in text
    assert "limet/changes/<YYYY-MM-DD>-<slug>/" in text
    assert "answer and date" in text


def test_u437_limet_test_usa_run_tests_con_il_bang_e_il_formato_letto_dal_ciclo():
    text = read("limet-test")
    assert re.search(r"^   `! uv run .*limet\.py\" run-tests -- ", text, re.M)
    for outcome in ("OK", "FAIL"):
        line = f"Test outcome: {outcome}"
        assert line in text
        assert cycle.TEST_OUTCOME_RE.search(line).group(1) == outcome
    assert "which single plausible alteration" in text


def test_u438_limet_archive_si_ferma_se_manca_qualcosa_e_ricorda_il_reindex_del_plugin():
    text = read("limet-archive")
    assert "stop" in text.lower() and "do not move anything" in text
    assert "ARCHIVE_ENTRY" in text and "limet/archive/" in text
    assert "Dashboard → Operazioni → Re-index" in text
    assert "Launcher" not in text
    assert text.index("do not move anything") < text.index("limet/archive/")


def test_u439_limet_bug_riproduce_prima_con_un_test_che_fallisce():
    text = read("limet-bug")
    assert "BUG_REPORT_TEMPLATE.md" in text
    assert text.index("Reproduce first") < text.index("smallest fix")


@pytest.mark.parametrize("name", NAMES)
def test_u440_nessuna_skill_chiede_all_agente_di_eseguire_test_o_build(name):
    text = read(name)
    if name in ("limet-task", "limet-test", "limet-bug"):
        assert "(R2)" in text
    assert not re.search(r"\b(mvnw|pytest|npm test|dotnet test)\b", text)


@pytest.mark.parametrize("name", NAMES)
def test_u441_testo_in_inglese_senza_parola_vietata_e_senza_percorsi_assoluti(name):
    text = read(name)
    body = text.replace("→", "")
    assert "claude" not in text.lower()
    assert not re.search(r"[A-Za-z]:[\\/]|[àèéìòù]", body)
    assert "(R9)" in text
