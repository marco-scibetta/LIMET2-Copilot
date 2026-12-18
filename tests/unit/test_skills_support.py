"""Tests of the support skills (CL-06.9, CL-06.10; T54, U442…U452)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "limet2-copilot"
SKILLS = PLUGIN / "skills"
NAMES = [
    "limet-analyze",
    "limet-cerebro",
    "limet-doctor",
    "limet-status",
    "limet-pr",
    "limet-setup",
    "limet-dashboard",
]
MANUAL_ONLY = {"limet-pr", "limet-setup", "limet-dashboard"}
PREFIX = 'uv run --no-project --quiet --python 3.12 "<plugin>/scripts/'
SETUP_PREFIX = 'uv run --no-project --no-config --managed-python --python 3.12 "<plugin>/scripts/setup.py"'
DOCS = [
    "module-map.md",
    "architecture.md",
    "decisions.md",
    "dependencies.md",
    "conventions.md",
    "glossary.md",
    "NON_TECHNICAL_SUMMARY.md",
]


def read(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")


def frontmatter(text: str) -> dict:
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "no frontmatter"
    return dict(line.split(": ", 1) for line in match.group(1).splitlines())


def script_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if re.search(r"scripts/\w+\.py", line)]


def test_u442_le_sette_skill_esistono():
    for name in NAMES:
        assert (SKILLS / name / "SKILL.md").is_file(), name


@pytest.mark.parametrize("name", NAMES)
def test_u443_frontmatter_con_nome_uguale_alla_cartella_e_descrizione_con_quando_usarla(name):
    meta = frontmatter(read(name))
    assert meta["name"] == name
    assert re.search(r"\bUse when\b", meta["description"])


@pytest.mark.parametrize("name", NAMES)
def test_u444_disable_model_invocation_solo_dove_previsto(name):
    meta = frontmatter(read(name))
    if name in MANUAL_ONLY:
        assert meta.get("disable-model-invocation") == "true"
    else:
        assert "disable-model-invocation" not in meta


@pytest.mark.parametrize("name", NAMES)
def test_u445_i_comandi_usano_la_forma_di_cl_01_6_con_il_plugin_assoluto(name):
    lines = script_lines(read(name))
    for line in lines:
        assert PREFIX in line or SETUP_PREFIX in line, line
    if name in {"limet-cerebro", "limet-doctor", "limet-status", "limet-pr", "limet-setup", "limet-dashboard"}:
        assert lines, name


@pytest.mark.parametrize("name", NAMES)
def test_u446_nessun_percorso_relativo_e_nomi_qualificati(name):
    text = read(name)
    assert not re.search(r"(?<!<plugin>/)scripts/\w+\.py", text)
    assert not re.search(r"(?<![\w/<])\.{1,2}[\\/]", text)
    assert not re.search(r"(?<!limet2-copilot:)\blimet-(writer|gate|analyzer)\b", text)
    assert not re.search(r"(?<!limet2-copilot:)(?<![\w-])/limet-", text)


def test_u447_limet_analyze_elenca_i_sette_documenti_in_docs_limet():
    text = read("limet-analyze")
    for doc in DOCS:
        assert f"`{doc}`" in text, doc
    assert "docs-limet/" in text
    assert "Write only inside `docs-limet/`" in text
    assert "limet2-copilot:limet-analyzer" in text


def test_u448_limet_analyze_chiede_conferma_se_il_flag_e_falso_prima_di_agire():
    text = read("limet-analyze")
    assert "analyze: true" in text
    assert "projects list --json" in text
    assert text.index("ask the user to confirm") < text.index("limet2-copilot:limet-analyzer")


def test_u449_limet_dashboard_avvia_il_comando_e_mostra_l_url():
    text = read("limet-dashboard")
    assert 'disponibile dalla 0005' not in text
    assert 'exits with 2' in text and '--stop' in text
    assert "<plugin>/scripts/limet.py\" dashboard" in text


def test_u450_limet_pr_non_esegue_commit_ne_push_e_non_sovrascrive():
    text = read("limet-pr")
    assert "never overwrites" in text
    assert "Do not commit, push" in text
    assert "<plugin>/scripts/limet.py\" <command>" in text


def test_u451_limet_setup_parte_da_check_e_chiede_approvazione_per_le_modifiche():
    text = read("limet-setup")
    assert text.index("`--check`") < text.index("`--sync`")
    assert "only after the user approves" in text
    assert "explicit request" in text
    assert "/limet2-copilot:limet-doctor" in text


def test_u452_limet_cerebro_e_status_non_modificano_senza_richiesta():
    assert "only after the user asks" in read("limet-cerebro")
    assert "Read-only" in read("limet-status")
    assert "limet2-copilot:limet-new" in read("limet-status")


# --- findings of the real Copilot CLI run (T58) -------------------------------------------------

COMMAND_SKILLS = [
    "limet-new", "limet-task", "limet-test", "limet-bug", "limet-archive",
    "limet-cerebro", "limet-doctor", "limet-status", "limet-pr", "limet-setup", "limet-dashboard",
]  # fmt: skip


@pytest.mark.parametrize("name", COMMAND_SKILLS)
def test_skill_con_comandi_vieta_il_cambio_di_cartella(name):
    testo = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    assert "never change directory" in testo, f"{name}: the model moved to the plugin folder and read the wrong project"


def test_limet_new_crea_la_cartella_prima_dello_scrittore():
    testo = (SKILLS / "limet-new" / "SKILL.md").read_text(encoding="utf-8")
    passo = next(r for r in testo.splitlines() if r.startswith("7."))
    assert passo.index("Create the folder") < passo.index("limet-writer") < passo.index("delegate")
    assert "cannot create folders" in passo