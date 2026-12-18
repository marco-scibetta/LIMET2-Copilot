"""T43: the rules/skills/agents probe plugin and the outcomes table recorded in DESIGN §1."""

import json
import re
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
SONDA = QUI.parent / "e2e" / "probe-ciclo-plugin"
DESIGN = QUI.parent.parent / "limet" / "changes" / "0004-ciclo-limet" / "DESIGN.md"


def _frontmatter(path: Path) -> dict:
    testo = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", testo, re.S)
    assert m, f"frontmatter missing in {path.name}"
    return dict(r.split(":", 1) for r in m.group(1).splitlines() if ":" in r)


def test_u323_manifest_e_skill_validi():
    manifest = json.loads((SONDA / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "probe-limet2-ciclo"
    fm = _frontmatter(SONDA / "skills" / "probe-skill" / "SKILL.md")
    assert fm["name"].strip() == "probe-skill"
    assert fm["description"].strip()


def test_u324_agenti_nelle_due_posizioni_con_token_distinti():
    a = SONDA / "agents" / "probe-agent-a.agent.md"
    b = SONDA / "com.github.copilot" / "agents" / "probe-agent-b.agent.md"
    assert _frontmatter(a)["name"].strip() == "probe-agent-a"
    assert _frontmatter(b)["name"].strip() == "probe-agent-b"
    assert "AGENT-A-TOKEN-7731" in a.read_text(encoding="utf-8")
    assert "AGENT-B-TOKEN-7731" in b.read_text(encoding="utf-8")


def test_u324_regole_nelle_due_posizioni_con_token_distinti():
    assert "RULE-A-7731" in (SONDA / "com.github.copilot" / "rules" / "probe-rules.md").read_text(encoding="utf-8")
    assert "RULE-B-7731" in (SONDA / "rules" / "probe-rules.md").read_text(encoding="utf-8")


def test_u325_design_registra_esiti_s01_s05_con_versione_cli():
    if not DESIGN.exists():
        pytest.skip("limet/ is local to the clone (A21) or the DESIGN was archived: the outcomes table is not available")
    testo = DESIGN.read_text(encoding="utf-8")
    assert "Copilot CLI 1.0.128" in testo
    for sid in ("S-01", "S-02", "S-03", "S-04", "S-05"):
        righe = [r for r in testo.splitlines() if r.startswith(f"| {sid} ")]
        assert len(righe) == 1, sid
        assert len([c for c in righe[0].split("|") if c.strip()]) == 5, sid
