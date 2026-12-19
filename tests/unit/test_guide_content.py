"""Content checks of the real guides in ``docs-src`` (change 0007, T111/T112)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "plugins" / "limet2-copilot" / "lib"))
import build_docs as bd  # noqa: E402
from limet2 import config_schema  # noqa: E402
from limet2.dashboard import doctor_it  # noqa: E402

LANGS = [lang for lang in bd.LANGS if (bd.SRC / lang).is_dir()]


@pytest.fixture(scope="module")
def pages():
    return {lang: {s: bd.render_page(bd.SRC, lang, s) for s in bd.PAGES} for lang in LANGS}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def test_u933_esistono_tutte_le_pagine_attese():
    for lang in LANGS:
        found = {p.stem for p in (bd.SRC / lang).glob("*.md")}
        assert found == set(bd.PAGES), lang
    assert "it" in LANGS


def test_u934_nessun_collegamento_interno_rotto(pages):
    for lang, plist in pages.items():
        for page in plist.values():
            for target, frag in page.links:
                assert target in plist, f"{lang}/{page.slug}: pagina {target}"
                if frag:
                    assert frag in plist[target].anchors, f"{lang}/{page.slug}: {target}#{frag}"


def test_u935_la_parola_claude_non_compare_nelle_guide(pages):
    for lang in LANGS:
        for md in (bd.SRC / lang).glob("*.md"):
            assert "claude" not in md.read_text(encoding="utf-8").lower(), md.name
    for plist in pages.values():
        for page in plist.values():
            assert "claude" not in page.html.lower()


def test_u936_ogni_chiave_di_configurazione_ha_un_ancora(pages):
    keys = [slug(k) for k in config_schema.SCHEMA]
    for k in config_schema.PROJECT_SCHEMA:
        if k.startswith(("db.", "vcs.")):
            keys.append(slug(k))
        else:
            keys.append("projects-" + slug(k))
    assert len(keys) > 50
    for lang, plist in pages.items():
        missing = [k for k in keys if k not in plist["impostazioni"].anchors]
        assert not missing, (lang, missing)


def test_u937_ogni_controllo_della_diagnostica_ha_una_voce(pages):
    assert len(doctor_it.TITLES) >= 12
    for lang, plist in pages.items():
        for title in doctor_it.TITLES:
            assert "check-" + slug(title) in plist["risoluzione-problemi"].anchors, (lang, title)


def test_u939_it_ed_en_hanno_le_stesse_ancore_e_gli_stessi_collegamenti(pages):
    assert set(pages) == {"it", "en"}
    for s in bd.PAGES:
        assert pages["it"][s].anchors == pages["en"][s].anchors, s
        assert [(a, b) for a, b in pages["it"][s].links] == [(a, b) for a, b in pages["en"][s].links], s
        assert [t[:2] for t in pages["it"][s].toc] == [t[:2] for t in pages["en"][s].toc], s


def test_u938_le_pagine_hanno_un_titolo_e_contenuto(pages):
    for lang, plist in pages.items():
        for page in plist.values():
            assert page.title and len(page.html) > 400, (lang, page.slug)
