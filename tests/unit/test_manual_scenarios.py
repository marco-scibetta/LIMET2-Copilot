"""Scenario coverage for the Italian manual (T135, U969-U970)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs-src" / "it" / "manuale" / "scenari.md"
SOURCE_EN = ROOT / "docs-src" / "en" / "manuale" / "scenari.md"
ANALYSIS = (
    ROOT / "docs-limet" / "analisi" / "ANALISI-FUNZIONALE.md"
).read_text(encoding="utf-8")
DOCTOR = (
    ROOT
    / "plugins"
    / "limet2-copilot"
    / "lib"
    / "limet2"
    / "doctor.py"
).read_text(encoding="utf-8")
EXCLUDED_UC = {"UC-01", "UC-21"}
EXCLUDED_RF = {"RF-46", "RF-49"}


def matrix_rows(source: Path = SOURCE) -> list[tuple[str, ...]]:
    rows = []
    for line in source.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| SCN-"):
            continue
        cells = tuple(cell.strip() for cell in line.strip("|").split("|"))
        assert len(cells) == 7, cells
        rows.append(cells)
    return rows


def tokens(rows, pattern):
    text = "\n".join("|".join(row) for row in rows)
    found = set(re.findall(pattern, text))
    prefix = pattern.split(r"-\d")[0]
    for start, end in re.findall(
        rf"({prefix}-\d{{2}})…({prefix}-\d{{2}})",
        text,
    ):
        a, b = int(start[-2:]), int(end[-2:])
        found.update(f"{prefix}-{number:02d}" for number in range(a, b + 1))
    return found


def source_ids(pattern: str) -> set[str]:
    return set(re.findall(pattern, ANALYSIS))


def test_u969_matrix_contract_and_complete_uc_rf_ui_cfg_vcs_coverage():
    rows = matrix_rows()
    assert rows
    ids = [row[0] for row in rows]
    assert ids == [f"SCN-{number:03d}" for number in range(1, len(ids) + 1)]
    assert len(ids) == len(set(ids))
    assert set(row[1] for row in rows) <= {"N", "E", "R", "T"}
    assert {"N", "E", "R", "T"} == set(row[1] for row in rows)

    uc = tokens(rows, r"UC-\d{2}")
    rf = tokens(rows, r"RF-\d{2}")
    ui = tokens(rows, r"UI-\d{2}")
    cfg = tokens(rows, r"CFG-\d{2}")
    vcs = tokens(rows, r"VCS-\d{2}")
    pg = tokens(rows, r"PG-\d{2}")

    expected_uc = source_ids(r"UC-\d{2}") - EXCLUDED_UC
    expected_rf = source_ids(r"RF-\d{2}") - EXCLUDED_RF
    assert expected_uc <= uc, expected_uc - uc
    assert expected_rf <= rf, expected_rf - rf
    assert expected_uc.isdisjoint(EXCLUDED_UC) is True
    assert uc.isdisjoint(EXCLUDED_UC) is True
    assert rf.isdisjoint(EXCLUDED_RF) is True
    assert {f"UI-{number:02d}" for number in range(1, 21)} <= ui
    assert {f"CFG-{number:02d}" for number in range(1, 9)} <= cfg
    assert {f"VCS-{number:02d}" for number in range(1, 9)} <= vcs
    assert {f"PG-{number:02d}" for number in range(1, 7)} <= pg

    for row in rows:
        assert row[2] != ""
        assert row[3] != ""
        assert row[4] != ""
        assert row[6] != ""


def test_u969_english_matrix_preserves_identifiers_types_and_coverage():
    rows_it = matrix_rows()
    rows_en = matrix_rows(SOURCE_EN)
    assert [row[0] for row in rows_en] == [row[0] for row in rows_it]
    assert [row[1] for row in rows_en] == [row[1] for row in rows_it]
    for pattern in (r"UC-\d{2}", r"RF-\d{2}", r"UI-\d{2}", r"CFG-\d{2}", r"VCS-\d{2}", r"PG-\d{2}"):
        assert tokens(rows_en, pattern) == tokens(rows_it, pattern)
    source_en = SOURCE_EN.read_text(encoding="utf-8")
    for row in rows_en:
        assert f"{{#{row[0].lower()}}}" in source_en, row[0]


def test_u969_doctor_inventory_is_covered_and_anchors_match_matrix():
    rows = matrix_rows()
    whole = "\n".join("|".join(row) for row in rows)
    doctor_ids = set(re.findall(r'Check\("([a-z0-9-]+)"', DOCTOR))
    generic_match = re.search(
        r"GENERIC_VARIABLES\s*=\s*\(([^)]*)\)",
        DOCTOR,
        flags=re.DOTALL,
    )
    assert generic_match
    generic = re.findall(r'"([A-Z0-9_]+)"', generic_match.group(1))
    doctor_ids.update(f"foreign-env-{name.lower()}" for name in generic)
    assert doctor_ids <= {
        token
        for row in rows
        for token in re.findall(r"[a-z][a-z0-9_-]*", row[6])
    }
    source = SOURCE.read_text(encoding="utf-8")
    for row in rows:
        scenario = row[0]
        assert f"{{#{scenario.lower()}}}" in source, scenario
    for excluded in ("UC-01", "UC-21", "RF-46", "RF-49"):
        assert excluded in source
        assert re.search(rf"\*\*{re.escape(excluded)}\*\*", source)
    assert re.search(
        r"\*\*UC-01\*\*:[^.\n]*non applicabile",
        source,
    )
    assert re.search(r"\*\*UC-21\*\*:[^.\n]*sviluppo", source)
    assert re.search(r"\*\*RF-46\*\*:[^.\n]*optimizzazioni interne", source)
    assert re.search(r"\*\*RF-49\*\*:[^.\n]*ambiente di sviluppo", source)
    assert "TST-28" in whole and "PG-06" in whole


def test_u970_non_reproducible_rows_have_explicit_reason_and_status():
    source = SOURCE.read_text(encoding="utf-8")
    for reason in (
        "non riproducibile",
        "istanze/token aziendali",
        "macchina pulita CI",
        "download Ollama",
    ):
        assert reason.lower() in source.lower()
    rows = matrix_rows()
    scenario_37 = next(row for row in rows if row[0] == "SCN-037")
    scenario_38 = next(row for row in rows if row[0] == "SCN-038")
    assert "non riproducibile" in scenario_37[6].lower()
    assert "CI" in scenario_38[6]
