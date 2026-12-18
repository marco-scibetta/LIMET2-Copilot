"""Tests of the always-on rules (CL-09; T51, U416…U420) and of the doctor check on the block."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from limet2 import doctor, home as home_mod, instructions, registry
from limet2.instructions import RULES, render_block, render_rules

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "limet2-copilot"
RULES_FILE = PLUGIN / "rules" / "limet-rules.md"
R1 = dict(RULES)["R1"]


def rules_text() -> str:
    return RULES_FILE.read_text(encoding="utf-8").replace("\r\n", "\n")


def r1_violations(folders: list[Path]) -> list[str]:
    """Lines of Markdown files that state the approval rule but not with the canonical R1 text."""
    bad = []
    for folder in folders:
        for path in sorted(folder.rglob("*.md")) if folder.exists() else []:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if "explicit OK" in line and not any(text in line for _, text in RULES):
                    bad.append(f"{path.name}:{number}")
    return bad


def test_u416_il_file_delle_regole_contiene_r1_r9_in_ordine():
    ids = re.findall(r"^- \*\*(R\d)\*\* ", rules_text(), re.M)
    assert ids == [f"R{n}" for n in range(1, 10)]


def test_u417_file_e_blocco_istruzioni_hanno_lo_stesso_testo():
    assert render_rules() in rules_text()
    assert render_rules() in render_block("demo")
    assert len(RULES) == 9 and len({rid for rid, _ in RULES}) == 9


def test_u418_regole_in_inglese_senza_la_parola_vietata_e_senza_percorsi():
    text = rules_text() + render_rules()
    assert "claude" not in text.lower()
    assert not re.search(r"[A-Za-z]:[\\/]|[àèéìòù]", text)
    assert "Launcher" not in text


def test_u419_r1_e_una_sola_formulazione_nel_plugin_e_nelle_guide():
    assert r1_violations([PLUGIN, REPO / "docs"]) == []
    assert R1 in rules_text()


def test_u420_il_controllo_su_r1_scopre_una_formulazione_diversa(tmp_path):
    (tmp_path / "SKILL.md").write_text(f"ok: {R1}\nWait for an explicit OK then go on.\n", encoding="utf-8")
    assert r1_violations([tmp_path]) == ["SKILL.md:2"]
    (tmp_path / "SKILL.md").write_text(f"ok: {R1}\n", encoding="utf-8")
    assert r1_violations([tmp_path]) == []


# --- doctor: the block is the only way the rules reach the agent (CL-09.2) ----------------


@pytest.fixture
def project(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    root = tmp_path / "proj"
    root.mkdir()
    slug = registry.add(home, {"name": "demo", "root": str(root)})
    return {"home": home, "root": root, "slug": slug}


def test_u420b_senza_blocco_warn_con_comando(project):
    check = doctor.check_instructions(project["root"], project["slug"])
    assert check.status == doctor.WARN
    assert f"--project {project['slug']}" in check.remedy and "instructions" in check.remedy


@pytest.mark.parametrize("target", ["copilot", "agents"])
def test_u420c_blocco_aggiornato_ok_per_entrambi_i_target(project, target):
    instructions.write(project["root"], project["slug"], target)
    check = doctor.check_instructions(project["root"], project["slug"])
    assert check.status == doctor.OK


def test_u420d_blocco_vecchio_warn_e_dopo_il_rilancio_ok(project):
    (project["root"] / "AGENTS.md").write_text(
        f"{instructions.START}\nold text\n{instructions.END}\n", encoding="utf-8"
    )
    check = doctor.check_instructions(project["root"], project["slug"])
    assert check.status == doctor.WARN and "out of date" in check.cause
    instructions.write(project["root"], project["slug"], "agents")
    assert doctor.check_instructions(project["root"], project["slug"]).status == doctor.OK


def test_u420e_blocco_con_crlf_e_considerato_aggiornato(project):
    path = project["root"] / "AGENTS.md"
    path.write_bytes(render_block(project["slug"]).replace("\n", "\r\n").encode("utf-8"))
    assert doctor.check_instructions(project["root"], project["slug"]).status == doctor.OK


def test_u420f_il_blocco_di_un_altro_progetto_non_conta(project):
    instructions.write(project["root"], "altro", "agents")
    assert doctor.check_instructions(project["root"], project["slug"]).status == doctor.WARN


def test_u420g_senza_radice_e_info():
    assert doctor.check_instructions(None, "demo").status == doctor.INFO


def test_u420h_il_doctor_completo_include_il_controllo_solo_con_un_progetto(project, tmp_path):
    from test_doctor import fake_http, fake_run, make_ctx  # same fixtures as the other doctor tests

    plugin = tmp_path / "plugin"
    plugin.mkdir()
    env = {"home": project["home"], "plugin": plugin, "cwd": tmp_path, "tmp": tmp_path}
    checks = doctor.run_checks(make_ctx(env, project=project["slug"], run=fake_run(), http=fake_http()))
    assert [c.status for c in checks if c.id == "instructions"] == [doctor.WARN]
    no_project = doctor.run_checks(make_ctx(env, run=fake_run(), http=fake_http()))
    assert not [c for c in no_project if c.id == "instructions"]
