"""Tests of the LIMET agents (CL-08; T52, U421…U427)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "limet2-copilot"
AGENTS = PLUGIN / "com.github.copilot" / "agents"
NAMES = ["limet-writer", "limet-gate", "limet-analyzer"]
EXPECTED_TOOLS = {
    "limet-writer": ["read", "search", "edit"],
    "limet-gate": ["read", "search", "cerebro/cerebro_search"],
    "limet-analyzer": ["read", "search", "edit"],
}


def parse(path: Path) -> tuple[dict, str]:
    """Split a ``.agent.md`` into its frontmatter (one ``key: value`` per line) and body."""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    assert match, f"{path.name}: no frontmatter"
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(": ")
        meta[key] = json.loads(value) if value.startswith("[") else value
    return meta, match.group(2)


def test_u421_gli_agenti_stanno_solo_nella_cartella_scoperta():
    assert sorted(p.name for p in AGENTS.glob("*.agent.md")) == sorted(f"{n}.agent.md" for n in NAMES)
    assert not (PLUGIN / "agents").exists()


@pytest.mark.parametrize("name", NAMES)
def test_u422_frontmatter_valido_con_nome_uguale_al_file(name):
    meta, body = parse(AGENTS / f"{name}.agent.md")
    assert meta["name"] == name
    assert meta["description"].strip()
    assert body.strip()
    assert set(meta) == {"name", "description", "tools"}


@pytest.mark.parametrize("name", NAMES)
def test_u423_strumenti_esatti_come_da_specifica(name):
    meta, _ = parse(AGENTS / f"{name}.agent.md")
    assert meta["tools"] == EXPECTED_TOOLS[name]


@pytest.mark.parametrize("name", NAMES)
def test_u424_nessun_agente_ha_execute_ne_model(name):
    meta, _ = parse(AGENTS / f"{name}.agent.md")
    assert "execute" not in meta["tools"]
    assert "model" not in meta


def test_u425_il_gate_non_puo_scrivere():
    meta, body = parse(AGENTS / "limet-gate.agent.md")
    assert "edit" not in meta["tools"]
    assert "VERDICT: pass" in body and "VERDICT: fail" in body


def test_u426_il_gate_esamina_registro_test_e_task():
    _, body = parse(AGENTS / "limet-gate.agent.md")
    for needle in ("TASK_LIST.md", "Registro modifiche", "tests"):
        assert needle in body


def test_u426b_il_writer_non_chiude_i_task_e_registra_le_modifiche():
    _, body = parse(AGENTS / "limet-writer.agent.md")
    assert "Never mark a task `done`" in body
    assert "Registro modifiche" in body


def test_u427_testo_in_inglese_senza_parola_vietata_ne_percorsi_assoluti():
    for name in NAMES:
        text = (AGENTS / f"{name}.agent.md").read_text(encoding="utf-8")
        assert "claude" not in text.lower()
        assert not re.search(r"[A-Za-z]:[\\/]|[àèéìòù]", text)
