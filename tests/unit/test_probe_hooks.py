"""T31: the payloads recorded by the hook probe (fixtures) and the probe results table (DESIGN §3)."""

import json
import re
from pathlib import Path

import pytest

QUI = Path(__file__).resolve().parent
FIXTURES = QUI.parent / "fixtures" / "hooks"
DESIGN = QUI.parent.parent / "limet" / "changes" / "0003-hook-guardrail" / "DESIGN.md"


def _carica(nome: str) -> dict:
    return json.loads((FIXTURES / nome).read_text(encoding="utf-8"))


@pytest.mark.parametrize("nome", ["post_create_camel.json", "post_apply_patch_camel.json"])
def test_fixture_camelcase_valida(nome):
    dati = _carica(nome)
    assert isinstance(dati["toolName"], str) and dati["toolName"]
    assert dati["toolResult"]["resultType"] == "success"
    assert "proj è prova" in dati["cwd"]


def test_fixture_camelcase_forme_di_toolargs():
    # The probe showed apply_patch carries a string while create/edit carry an object.
    assert isinstance(_carica("post_create_camel.json")["toolArgs"], dict)
    patch = _carica("post_apply_patch_camel.json")["toolArgs"]
    assert isinstance(patch, str)
    assert re.findall(r"^\*\*\* (Add|Update) File: (.+)$", patch, re.M) == [("Add", "b.txt"), ("Update", "c.txt")]


def test_fixture_snake_case_valida():
    dati = _carica("post_edit_snake.json")
    assert dati["tool_name"] == "Edit"
    assert "file_path" in dati["tool_input"]
    assert dati["tool_result"]["result_type"] == "success"
    assert "toolName" not in dati


def test_fixture_precompact():
    dati = _carica("pre_compact.json")
    assert dati["trigger"] == "auto"
    assert dati["transcriptPath"]


def test_esiti_sonda_completi():
    if not DESIGN.exists():
        pytest.skip("DESIGN archiviato: la tabella degli esiti non è più al suo posto")
    testo = DESIGN.read_text(encoding="utf-8")
    sezione = testo.split("## 3. Esito della sonda", 1)[1]
    righe = [r for r in sezione.splitlines() if r.startswith("| ") and not r.startswith("| ---") and not r.startswith("| Domanda")]
    assert len(righe) >= 9
    for riga in righe:
        celle = [c.strip() for c in re.split(r"(?<!\\)\|", riga.strip().strip("|"))]
        assert len(celle) == 3, riga
        assert all(c and c != "—" for c in celle), riga
