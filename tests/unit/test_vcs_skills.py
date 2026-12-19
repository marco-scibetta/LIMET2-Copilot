"""T103: the optional VCS steps of the cycle skills (U900…U904)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from limet2.vcs.ops import OPS, WRITE_OPS

SKILLS = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot" / "skills"
WITH_VCS = ("limet-new", "limet-bug", "limet-archive", "limet-pr", "limet-task")


def text(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def vcs_ops(body: str) -> set[str]:
    return set(re.findall(r"`vcs ([a-z-]+)", body))


@pytest.mark.parametrize("name", WITH_VCS)
def test_u900_ogni_skill_descrive_il_passo_vcs_solo_con_vcs_attivo(name):
    body = text(name)
    assert vcs_ops(body)
    assert "`vcs.enabled`" in body
    assert "otherwise run no `vcs` command at all" in body


def test_u901_le_altre_skill_non_usano_vcs():
    others = [p.name for p in SKILLS.iterdir() if p.is_dir() and p.name not in WITH_VCS]
    assert others
    for name in others:
        assert "`vcs " not in text(name), name


@pytest.mark.parametrize("name", WITH_VCS)
def test_u902_le_operazioni_citate_esistono(name):
    assert vcs_ops(text(name)) <= (set(OPS) | {"apply"}) - {"test", "detect"}


@pytest.mark.parametrize("name", WITH_VCS)
def test_u903_ogni_scrittura_citata_passa_da_anteprima_e_ok(name):
    body = text(name)
    if vcs_ops(body) & set(WRITE_OPS):
        assert "vcs apply --yes <id>" in body
        assert "only after the user approves" in body


def test_u904_le_skill_non_chiudono_ne_uniscono():
    for name in WITH_VCS:
        body = text(name)
        assert not re.search(r"vcs (merge|close|push)", body)
    assert "never merge or close" in text("limet-pr")
    assert "Never close the issue" in text("limet-archive")
