"""U627-U642 (parte pytest): la build del frontend in dashboard/dist e i sorgenti (T71, DB-09)."""

import re
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "limet2-copilot"
DIST = PLUGIN / "dashboard" / "dist"
SRC = PLUGIN / "dashboard" / "frontend" / "src"
# URL che React e il DOM contengono come identificatori o testo di errore: non vengono mai richiesti
NOT_FETCHED = {
    "http://www.w3.org/1998/Math/MathML",
    "http://www.w3.org/1999/xlink",
    "http://www.w3.org/2000/svg",
    "http://www.w3.org/XML/1998/namespace",
    "https://react.dev/errors/",
}
PALETTE = {
    "--bg": "#141618",
    "--bg-sidebar": "#1a1d20",
    "--surface": "#202428",
    "--surface-2": "#282d32",
    "--border": "#32383e",
    "--text": "#e6e8ea",
    "--text-muted": "#9aa1a9",
    "--accent": "#22c55e",
    "--accent-hover": "#4ade80",
    "--warning": "#f59e0b",
    "--danger": "#f87171",
    "--info": "#38bdf8",
}


def built() -> list[Path]:
    files = [p for p in DIST.rglob("*") if p.is_file()]
    assert files, "dashboard/dist è vuota: esegui npm run build in dashboard/frontend"
    return files


def test_u627_dist_ha_index_e_risorse_relative():
    index = (DIST / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"https?://", index)
    refs = re.findall(r'(?:src|href)="([^"]+)"', index)
    assert refs and all(r.startswith("./assets/") or r == "data:," for r in refs), refs


def test_u628_nessuna_risorsa_esterna_nella_build():
    for path in built():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for url in re.findall(r"https?://[^\"'`\s)\\]+", text):
            assert url in NOT_FETCHED, f"{path.name}: {url}"
        assert "@import" not in text and not re.search(r"url\(\s*['\"]?https?:", text), path.name


def test_u629_nessun_font_o_script_remoto_negli_html_e_nei_css():
    for path in built():
        if path.suffix in {".html", ".css"}:
            assert not re.search(r"https?://", path.read_text(encoding="utf-8")), path.name


def test_u630_la_parola_vietata_non_compare_ne_nella_build_ne_nei_sorgenti():
    word = "cla" + "ude"
    for path in [*built(), *SRC.rglob("*"), PLUGIN / "dashboard" / "frontend" / "package.json"]:
        if path.is_file():
            assert word not in path.read_text(encoding="utf-8", errors="ignore").lower(), path


@pytest.mark.parametrize("token,value", sorted(PALETTE.items()))
def test_u631_i_token_della_palette_sono_nel_css_compilato(token, value):
    css = "".join(p.read_text(encoding="utf-8") for p in built() if p.suffix == ".css")
    assert re.search(re.escape(token) + r":\s*" + re.escape(value), css), token


def test_u632_font_di_sistema_e_nessun_font_face():
    css = "".join(p.read_text(encoding="utf-8") for p in built() if p.suffix == ".css")
    assert "@font-face" not in css
    assert "system-ui" in css and "Georgia" in css and "Cascadia Code" in css


def test_u633_il_css_ha_il_focus_visibile_e_il_pannello_a_scomparsa():
    css = (SRC / "theme.css").read_text(encoding="utf-8")
    assert ":focus-visible" in css
    assert "max-width: 900px" in css


def test_u634_il_guscio_etichetta_le_icone_e_gestisce_il_token():
    app = (SRC / "App.tsx").read_text(encoding="utf-8")
    assert app.count('aria-label=') >= 8
    assert "X-Limet-Token" in (SRC / "api.ts").read_text(encoding="utf-8")
