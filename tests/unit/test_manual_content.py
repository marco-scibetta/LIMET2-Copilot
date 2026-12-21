"""Manual content and canonical playground exercise rendering (T135, U968)."""

from __future__ import annotations

import json
import re
import sys
import html
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import build_docs as bd  # noqa: E402

MANUAL = {
    lang: ROOT / "docs-src" / lang / "manuale"
    for lang in ("it", "en")
}
PLAYGROUND = ROOT / "plugins" / "limet2-copilot" / "playground"
EXPECTED_HEADINGS = {
    "index": {"indice-uso", "indice-capitoli", "indice-regole"},
    "01-concetti": {"cap-01-glossario", "cap-01-flusso"},
    "02-installazione": {"cap-02-installazione", "cap-02-setup", "cap-02-verifica"},
    "03-dashboard": {"cap-03-home", "cap-03-impostazioni", "cap-03-doctor"},
    "04-ciclo-limet": {
        "cap-04-flusso",
        "cap-04-esempio",
        "cap-04-regole",
        "cap-04-stop",
        "cap-04-stato",
        "cap-04-test",
        "cap-04-bug",
        "cap-04-pr",
    },
    "05-cerebro-graphify": {"cap-05-cerebro", "cap-05-ricerca", "cap-05-graphify"},
    "06-db-mcp": {"cap-06-scopo", "cap-06-read-only", "cap-06-errori"},
    "07-hook-guardrail": {"cap-07-eventi", "cap-07-guardrail", "cap-07-changelog"},
    "08-repository-remoti": {"cap-08-opt-in", "cap-08-operazioni", "cap-08-anteprima"},
    "09-vscode": {"cap-09-agent-mode", "cap-09-hook", "cap-09-limiti"},
    "10-risoluzione-problemi": {"cap-10-metodo", "cap-10-servizi", "cap-10-documentazione"},
    "11-comandi": {"cap-11-limet", "cap-11-cerebro", "cap-11-playground"},
    "scenari": {"scenari-metodo", "scenari-matrice", "scenari-esclusioni"},
    "playground": {"cap-pg-introduzione", "cap-pg-sicurezza"},
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def plain(value: str) -> str:
    text = re.sub(r"`([^`]*)`", r"\1", html.unescape(value))
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([;,.])", r"\1", text)


def test_u968_all_manual_pages_have_titles_anchors_and_meta():
    for lang, folder in MANUAL.items():
        assert {path.stem for path in folder.glob("*.md")} == set(bd.MANUAL_PAGES)
    meta = read_json(MANUAL["it"] / "meta.json")
    assert read_json(MANUAL["en"] / "meta.json") == meta
    plugin = read_json(ROOT / "plugins" / "limet2-copilot" / "plugin.json")
    assert meta == {
        "schema_version": 1,
        "copilot_cli_version": "1.0.129",
        "collated_at": "2026-12-20",
    }

    files = bd.build_book(bd.MANUAL_BOOK)
    anchor_sets: dict[str, dict[str, set[str]]] = {"it": {}, "en": {}}
    for lang, folder in MANUAL.items():
        for slug, required in EXPECTED_HEADINGS.items():
            text = (folder / f"{slug}.md").read_text(encoding="utf-8")
            assert re.search(r"^# ", text, flags=re.MULTILINE), f"{lang}/{slug}"
            anchors = set(re.findall(r"\{#([a-z0-9][a-z0-9-]*)\}", text))
            anchor_sets[lang][slug] = anchors
            assert required <= anchors, (lang, slug, required - anchors)
            fragment = json.loads(files[f"fragments/manuale/{lang}/{slug}.json"])
            assert fragment["title"]
            assert fragment["toc"]
            assert fragment["anchors"]
            soup = BeautifulSoup(fragment["html"], "html.parser")
            version_note = soup.get_text(" ", strip=True)
            assert f"Plugin {plugin['version']}" in version_note
            assert f"GitHub Copilot CLI {meta['copilot_cli_version']}" in version_note
            assert meta["collated_at"] in version_note
            assert soup.find("script") is None
            assert not soup.select("[onclick], [onload], [onerror]")
            if lang == "en" and slug == "playground":
                assert "<strong>Scenari:</strong>" not in fragment["html"]
                assert "<strong>Scenarios:</strong>" in fragment["html"]
    assert anchor_sets["it"] == anchor_sets["en"]


def test_u968_playground_page_is_rendered_from_canonical_catalog():
    for lang, folder in MANUAL.items():
        source = (folder / "playground.md").read_text(encoding="utf-8")
        assert source.count(bd.PLAYGROUND_MARKER) == 1
        assert not re.search(r"^## PG-", source, flags=re.MULTILINE)

    catalog = read_json(PLAYGROUND / "exercises.json")
    built = bd.build_book(bd.MANUAL_BOOK)
    for lang in ("it", "en"):
        fragment = json.loads(built[f"fragments/manuale/{lang}/playground.json"])
        soup = BeautifulSoup(fragment["html"], "html.parser")
        rendered = soup.get_text("\n", strip=True)
        code_blocks = [code.get_text().strip() for code in soup.select("code")]

        for exercise in catalog["exercises"]:
            localized = exercise if lang == "it" else exercise["i18n"]["en"]
            ident = exercise["id"]
            assert f"{ident} — {localized['title']}" in rendered
            assert ident.lower() in fragment["anchors"]
            assert localized["summary"] in rendered
            assert localized["expected"]["summary"] in rendered
            assert localized["expected"]["example"] in code_blocks
            for index, step in enumerate(exercise["steps"]):
                action = step["action"] if lang == "it" else localized["steps"][index]
                assert action in rendered
                for command in (step.get("commands") or {}).values():
                    assert command in code_blocks
                if step.get("copilot"):
                    assert step["copilot"] in code_blocks
                if step.get("dashboard_path"):
                    assert step["dashboard_path"] in rendered
            for value in (
                *localized["prerequisites"],
                *localized["verify"],
                *localized["restore"],
            ):
                assert plain(value) in plain(rendered)
            for error in localized["common_errors"]:
                assert error["symptom"] in rendered
                assert error["remedy"] in rendered
            estimate_label = "Tempo stimato" if lang == "it" else "Estimated time"
            assert f"{estimate_label}: {exercise['estimated_minutes']}" in plain(rendered)
            for scenario in exercise["scenarios"]:
                anchor = scenario["id"].lower()
                assert soup.find("a", href=f"#/manuale/scenari?lingua={lang}&ancora={anchor}")
            for use_case in exercise["use_cases"]:
                anchor = use_case.lower()
                assert soup.find("a", href=f"#/manuale/scenari?lingua={lang}&ancora={anchor}")


def test_manual_links_to_guide_and_exposes_no_pending_heading():
    files = bd.build_book(bd.MANUAL_BOOK)
    combined = "\n".join(
        value
        for name, value in files.items()
        if name.endswith(".json") and name.startswith("fragments/manuale/")
    )
    assert "#/documentazione/guide/" in combined
    assert "funzione pianificata" not in combined.lower()
    assert "da implementare" not in combined.lower()


def test_u987_workflow_guides_and_manual_are_operational_and_parallel():
    required_anchors = {
        "ciclo",
        "ciclo-preparazione",
        "ciclo-proporre",
        "ciclo-costruire",
        "ciclo-testare",
        "ciclo-gate",
        "ciclo-archiviare",
        "bug",
        "bug-classifica",
        "bug-riproduci",
        "stato",
        "stato-ripresa",
        "pr",
        "pr-passaggi",
        "regole-sintesi",
        "regole-gate",
    }
    workflow_sources = []
    anchor_sets = []
    for lang in ("it", "en"):
        source = (ROOT / "docs-src" / lang / "workflow.md").read_text(encoding="utf-8")
        anchors = set(re.findall(r"\{#([a-z0-9][a-z0-9-]*)\}", source))
        anchor_sets.append(anchors)
        assert required_anchors <= anchors, (lang, required_anchors - anchors)
        for command in ("limet-new", "limet-task", "limet-test", "limet-gate", "limet-archive"):
            assert command in source
        for artifact in ("CHANGE_PROPOSAL", "SPEC.md", "TASK_LIST.md", "TEST_PLAN.md"):
            assert artifact in source
        workflow_sources.append(source)
    assert anchor_sets[0] == anchor_sets[1]

    for manual_dir in MANUAL.values():
        manual = (manual_dir / "04-ciclo-limet.md").read_text(encoding="utf-8")
        for command in ("limet-new", "limet-task", "limet-test", "limet-gate", "limet-archive", "limet-analyze", "limet-doctor", "limet-status", "limet-pr"):
            assert command in manual
        assert "VERDICT: pass" in manual
    assert "Output atteso" in workflow_sources[0] or "Output atteso" in manual

