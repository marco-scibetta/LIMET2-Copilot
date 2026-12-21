"""Packaged sample projects and exercise contracts for the playground (T133, U963)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker, ValidationError

from limet2 import home as home_mod, ingest
from limet2 import playground as pg, registry

PLAYGROUND = Path(home_mod.PLUGIN_DIR) / "playground"
EXERCISE_IDS = [f"PG-{number:02d}" for number in range(1, 7)]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validator(path: Path) -> Draft202012Validator:
    schema = read_json(path)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def test_u963_sample_projects_are_complete_safe_and_below_one_mib():
    hashes = pg._sample_hashes(PLAYGROUND)
    assert set(hashes) == set(pg.SAMPLE_NAMES)
    files = sorted(path for path in PLAYGROUND.rglob("*") if path.is_file())
    assert sum(path.stat().st_size for path in files) < 1024 * 1024
    assert all(not path.is_symlink() for path in PLAYGROUND.rglob("*"))

    for name in pg.SAMPLE_NAMES:
        project = PLAYGROUND / name
        assert (project / "README.md").is_file()
        docs = sorted((project / "docs").glob("*.md"))
        assert len(docs) == 3
        assert all(path.stat().st_size > 20 for path in docs)
        text = "\n".join(path.read_text(encoding="utf-8") for path in docs)
        assert "pg_" not in text.lower()
    assert (PLAYGROUND / "pg-shop" / "docs" / "resi.md").is_file()
    assert (PLAYGROUND / "pg-lib" / "docs" / "prestiti.md").is_file()


def test_u963_registry_has_docs_link_and_vcs_off(tmp_path):
    home = tmp_path / "playground"
    workspace = home / "workspace"
    workspace.mkdir(parents=True)
    for name in pg.SAMPLE_NAMES:
        shutil.copytree(PLAYGROUND / name, workspace / name)

    pg._write_sample_registry(home)
    actual = registry.load(home)

    assert set(actual) == {"pg_lib", "pg_shop"}
    assert actual["pg_shop"]["linked"] == ["pg_lib"]
    assert actual["pg_lib"]["linked"] == []
    for slug, folder in (("pg_shop", "pg-shop"), ("pg_lib", "pg-lib")):
        entry = actual[slug]
        assert Path(entry["root"]) == workspace / folder
        assert entry["docs"] == ["docs"]
        assert entry["vcs"]["enabled"] is False


def test_exercise_catalog_is_schema_valid_and_canonical():
    catalog = read_json(PLAYGROUND / "exercises.json")
    validator(PLAYGROUND / "exercises.schema.json").validate(catalog)
    ids = [item["id"] for item in catalog["exercises"]]
    assert ids == EXERCISE_IDS
    assert len(set(ids)) == len(ids)
    report_schema = read_json(PLAYGROUND / "report.schema.json")
    assert (
        report_schema["properties"]["catalog_version"]["const"]
        == catalog["catalog_version"]
    )

    for exercise in catalog["exercises"]:
        assert exercise["requirements"]
        assert exercise["use_cases"]
        assert exercise["scenarios"]
        assert exercise["prerequisites"]
        assert exercise["expected"]["summary"] and exercise["expected"]["example"]
        assert exercise["verify"] and exercise["restore"] and exercise["common_errors"]
        assert any(
            step.get("commands") or step.get("dashboard_path") or step.get("copilot")
            for step in exercise["steps"]
        )
        for step in exercise["steps"]:
            commands = step.get("commands")
            if commands:
                assert set(commands) == {"powershell", "bash"}
                assert all(value.strip() for value in commands.values())
                assert all("<limet>" not in value and "<cerebro>" not in value for value in commands.values())
                if "start-playground" in commands["bash"]:
                    assert commands["bash"].endswith("start-playground.sh\"")
                    assert commands["powershell"].endswith("start-playground.ps1\"")
                    continue
                script = "scripts\\cerebro.py" if "cerebro.py" in commands["powershell"] else "scripts\\limet.py"
                assert script in commands["powershell"].replace("/", "\\")
                assert script.replace("\\", "/") in commands["bash"]
                assert all(value.startswith("uv run --no-project --quiet --python 3.12 ") for value in commands.values())
            if "dashboard_path" in step:
                assert step["dashboard_path"].startswith("#/")
        translated = exercise["i18n"]["en"]
        assert translated["title"] and translated["summary"]
        assert translated["prerequisites"]
        assert len(translated["steps"]) == len(exercise["steps"])
        assert translated["expected"]["summary"] and translated["expected"]["example"]
        assert translated["verify"] and translated["restore"]
        assert len(translated["common_errors"]) == len(exercise["common_errors"])
    assert catalog["exercises"][0]["steps"][-1]["copilot"] == "/limet2-copilot:limet-dashboard"
    assert '"points": 3' in catalog["exercises"][1]["expected"]["example"]
    docs = sorted((PLAYGROUND / "pg-shop" / "docs").glob("*.md"))
    assert len(docs) == 3
    assert sum(len(ingest.chunk(path.read_text(encoding="utf-8"))) for path in docs) == 3


def exercise_report() -> dict:
    stamp = "2026-12-20T15:00:00+00:00"
    return {
        "schema_version": 1,
        "catalog_version": "0009.1",
        "plugin_version": "0.3.0",
        "copilot_cli_version": "1.0.128",
        "generated_at": stamp,
        "manifest_id": "manifest-t133",
        "results": [
            {
                "exercise_id": exercise_id,
                "status": "passed",
                "started_at": stamp,
                "completed_at": stamp,
                "duration_seconds": 60,
                "evidence": [f"output-{exercise_id}.txt"],
                "notes": "verificato",
            }
            for exercise_id in EXERCISE_IDS
        ],
        "reset": {
            "performed": True,
            "same_as_baseline": True,
            "consecutive_resets": 2,
            "evidence": ["reset-tree-diff.txt"],
        },
        "isolation": {
            "external_collections_unchanged": True,
            "before": {"CRB_existing": 12},
            "after": {"CRB_existing": 12},
            "evidence": ["qdrant-count-before-after.json"],
        },
    }


def test_report_schema_requires_every_catalog_exercise_exactly_once():
    schema_validator = validator(PLAYGROUND / "report.schema.json")
    report = exercise_report()
    schema_validator.validate(report)

    missing = exercise_report()
    missing["results"].pop()
    with pytest.raises(ValidationError):
        schema_validator.validate(missing)

    duplicate = exercise_report()
    duplicate["results"][-1]["exercise_id"] = duplicate["results"][0]["exercise_id"]
    with pytest.raises(ValidationError):
        schema_validator.validate(duplicate)

    assert [item["exercise_id"] for item in report["results"]] == EXERCISE_IDS
    assert all(item["status"] == "passed" for item in report["results"])
    assert report["reset"]["same_as_baseline"] is True
    assert report["isolation"]["before"] == report["isolation"]["after"]


def test_sample_content_is_copied_not_replaced_during_reset(tmp_path):
    home = tmp_path / "playground"
    (home / "workspace").mkdir(parents=True)
    for name in pg.SAMPLE_NAMES:
        shutil.copytree(PLAYGROUND / name, home / "workspace" / name)
    before = {
        relative.as_posix(): relative.read_bytes()
        for relative in (home / "workspace").rglob("*")
        if relative.is_file()
    }

    pg._copy_samples(home, PLAYGROUND)
    after = {
        relative.as_posix(): relative.read_bytes()
        for relative in (home / "workspace").rglob("*")
        if relative.is_file()
    }
    assert after == before


def test_tst28_report_is_schema_valid_and_all_exercises_passed():
    report_path = (
        Path(__file__).resolve().parents[2]
        / "tests"
        / "manual"
        / "playground"
        / "0.3.0.json"
    )
    report = read_json(report_path)
    validator(PLAYGROUND / "report.schema.json").validate(report)
    results = report["results"]
    assert [item["exercise_id"] for item in results] == EXERCISE_IDS
    assert all(item["status"] == "passed" for item in results)
    assert report["reset"]["performed"] is True
    assert report["reset"]["same_as_baseline"] is True
    assert report["reset"]["consecutive_resets"] >= 2
    assert report["isolation"]["external_collections_unchanged"] is True
    assert report["isolation"]["before"] == report["isolation"]["after"]
