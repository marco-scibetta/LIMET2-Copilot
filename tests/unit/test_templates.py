"""Tests of the bundled templates (CL-07; T55, U453…U458)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "limet2-copilot"
SKILLS = PLUGIN / "skills"
LANGS = ("it", "en")

# Template files bundled in each skill; CROSS_PROJECT is left out on purpose (workspace use, 0006).
BUNDLED = {
    "limet-new": ["PLAN", "CHANGE_PROPOSAL", "SPEC", "DESIGN", "TASK_LIST", "TASK"],
    "limet-test": ["TEST_PLAN", "TEST_EXECUTION", "E2E_VERIFICATION"],
    "limet-bug": ["BUG_REPORT"],
    "limet-archive": ["ARCHIVE_ENTRY"],
    "limet-analyze": [
        "CODEBASE_ANALYSIS",
        "MODULE_MAP",
        "ARCHITECTURE",
        "CONVENTIONS",
        "GLOSSARY",
        "NON_TECHNICAL_SUMMARY",
    ],
}
ALL = [(skill, name) for skill, names in BUNDLED.items() for name in names]

# Second-level headings of the LIMET2 templates (English, normalized), in order.
LIMET2 = {
    "PLAN": [
        "metadata", "goal", "scope", "current state", "open contextual questions",
        "proposed approach", "activity list", "verification strategy", "risks and impacts",
        "operational notes",
    ],
    "CHANGE_PROPOSAL": [
        "metadata", "why", "what changes", "capability", "impact", "open contextual questions",
        "verification strategy", "outcome",
    ],
    "SPEC": [
        "metadata", "capability description", "requirements", "constraints and edge cases",
        "out of scope", "traceability to tests",
    ],
    "TASK_LIST": ["status legend", "task table", "test strategy", "change log", "implementation outcome"],
    "TEST_PLAN": [
        "references", "verification scope", "planned unit tests", "planned e2e tests",
        "required test data", "cases excluded from testing", "who runs", "re-runnable test commands",
    ],
    "E2E_VERIFICATION": [
        "references", "preconditions", "pre-verification state", "verification steps",
        "post-verification state", "edge cases to verify", "execution outcome",
    ],
    "BUG_REPORT": [
        "metadata", "observed behavior", "expected behavior", "steps to reproduce", "environment",
        "root cause analysis", "impact", "proposed fix", "verification strategy",
        "linked verification tasks", "outcome",
    ],
    "ARCHIVE_ENTRY": [
        "metadata", "summary", "linked documents", "key decisions made during the work",
        "final verification outcome", "lessons learned", "context re-indexing",
    ],
}
# The explicit list of differences allowed by CL-07.1 / TST-14: renamed headings, added headings.
RENAMED = {
    "objective": "goal",
    "todo/activity list": "activity list",
    "capabilities": "capability",
    "out of spec": "out of scope",
    "who executes": "who runs",
    "re-index context": "context re-indexing",
}
ADDED = {"PLAN": ["plan update history"]}
WITHOUT_COUNTERPART = ["TEST_EXECUTION", "DESIGN", "TASK", "CODEBASE_ANALYSIS", "MODULE_MAP", "ARCHITECTURE",
                       "CONVENTIONS", "GLOSSARY", "NON_TECHNICAL_SUMMARY"]


def path_of(skill: str, name: str, lang: str) -> Path:
    return SKILLS / skill / "templates" / lang / f"{name}_TEMPLATE.md"


def headings(text: str) -> list[tuple[int, str]]:
    """(level, title) of every heading outside fenced code blocks."""
    out, fenced = [], False
    for line in text.replace("\r\n", "\n").splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        match = re.match(r"(#{1,6}) (.+)", line)
        if match and not fenced:
            out.append((len(match.group(1)), match.group(2).strip()))
    return out


def normalize(title: str) -> str:
    title = re.sub(r"^\d+\.\s*", "", title)
    title = re.split(r"\s+[—(]", title)[0]
    return title.strip().lower()


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("skill,name", ALL)
def test_u453_ogni_template_e_nella_skill_che_lo_usa_in_it_e_en(skill, name, lang):
    path = path_of(skill, name, lang)
    assert path.is_file(), path
    assert path.stat().st_size > 200


@pytest.mark.parametrize("skill", BUNDLED)
def test_u454_la_skill_cita_la_cartella_dei_suoi_template_e_ogni_nome(skill):
    text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    assert f"<plugin>/skills/{skill}/templates/<language>/" in text
    for name in BUNDLED[skill]:
        assert f"`{name}`" in text or f"{name}_TEMPLATE.md" in text, name


def test_u455_non_ci_sono_template_orfani_o_fuori_elenco():
    found = {(p.parts[-4], p.name[: -len("_TEMPLATE.md")]) for p in SKILLS.glob("*/templates/*/*_TEMPLATE.md")}
    assert found == set(ALL)
    assert {p.parent.name for p in SKILLS.glob("*/templates/*/*")} == set(LANGS)


@pytest.mark.parametrize("name", sorted(LIMET2))
def test_u456_le_intestazioni_di_secondo_livello_sono_quelle_di_limet2_salvo_le_differenze_elencate(name):
    skill = next(s for s, n in ALL if n == name)
    text = path_of(skill, name, "en").read_text(encoding="utf-8")
    titles = [normalize(t) for lvl, t in headings(text) if lvl == 2]
    for added in ADDED.get(name, []):
        assert added in titles, added
        titles.remove(added)
    assert [RENAMED.get(t, t) for t in titles] == LIMET2[name]


@pytest.mark.parametrize("skill,name", ALL)
def test_u457_italiano_e_inglese_hanno_la_stessa_struttura(skill, name):
    levels = {
        lang: [lvl for lvl, _ in headings(path_of(skill, name, lang).read_text(encoding="utf-8"))]
        for lang in LANGS
    }
    assert levels["it"] == levels["en"]
    assert levels["it"]


@pytest.mark.parametrize("lang", LANGS)
def test_u458_codebase_analysis_presente_e_nessun_nome_vietato_nei_template(lang):
    analysis = path_of("limet-analyze", "CODEBASE_ANALYSIS", lang).read_text(encoding="utf-8")
    assert len(analysis) > 3000
    for skill, name in ALL:
        text = path_of(skill, name, lang).read_text(encoding="utf-8")
        assert "claude" not in text.lower(), (skill, name)


def test_u458b_i_template_senza_controparte_in_limet2_sono_dichiarati():
    bundled = {name for _, name in ALL}
    assert set(LIMET2) | set(WITHOUT_COUNTERPART) == bundled
