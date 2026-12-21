"""T108/T109: the HTML guide generator (U905…U924)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import build_docs as bd  # noqa: E402

PAGES = ("uno", "due", "tre")
MERMAID = "graph LR\n  A --> B"
MANUAL = ("index", "uno")
MANUAL_PAGES = (
    "index",
    "01-concetti",
    "02-installazione",
    "03-dashboard",
    "04-ciclo-limet",
    "05-cerebro-graphify",
    "06-db-mcp",
    "07-hook-guardrail",
    "08-repository-remoti",
    "09-vscode",
    "10-risoluzione-problemi",
    "11-comandi",
    "scenari",
    "playground",
)


def page(title: str, extra: str = "") -> str:
    return f"# {title}\n\nIntro.\n\n## Sezione A {{#sez-a}}\n\nTesto A.\n\n### Dettaglio {{#sez-a-dettaglio}}\n\nAltro.\n\n{extra}"


@pytest.fixture
def src(tmp_path):
    for lang in ("it", "en"):
        d = tmp_path / lang
        d.mkdir()
        for slug in PAGES:
            (d / f"{slug}.md").write_text(page(f"Pagina {slug} {lang}"), encoding="utf-8")
    return tmp_path


def make(src, **kw):
    return bd.build(src, pages=PAGES, **kw)


def write(src, lang, slug, text):
    (src / lang / f"{slug}.md").write_text(text, encoding="utf-8")


def test_u905_ancore_esplicite_e_indice_di_pagina(src):
    files = make(src)
    html = files["it/uno.html"]
    assert '<h2 id="sez-a">Sezione A</h2>' in html
    assert '<h3 id="sez-a-dettaglio">Dettaglio</h3>' in html
    assert '<h1 id="top">Pagina uno it</h1>' in html
    assert '<li class="l2"><a href="#sez-a">Sezione A</a></li>' in html
    assert '<li class="l3"><a href="#sez-a-dettaglio">Dettaglio</a></li>' in html
    assert "{#" not in html


def test_u906_intestazione_senza_ancora_e_un_errore(src):
    write(src, "it", "uno", "# T\n\n## Senza ancora\n")
    with pytest.raises(bd.DocError, match="it/uno.md.*senza ancora"):
        make(src)


def test_u907_ancora_duplicata_e_livello_4_rifiutati(src):
    write(src, "it", "uno", "# T\n\n## A {#x}\n\n## B {#x}\n")
    with pytest.raises(bd.DocError, match="duplicata"):
        make(src)
    write(src, "it", "uno", "# T\n\n#### Quattro {#q}\n")
    with pytest.raises(bd.DocError, match="livelli"):
        make(src)


def test_u908_pagina_mancante_e_senza_titolo(src):
    (src / "en" / "tre.md").unlink()
    with pytest.raises(bd.DocError, match="en/tre.md: pagina mancante"):
        make(src)
    write(src, "en", "tre", "Solo testo\n")
    with pytest.raises(bd.DocError, match="manca il titolo"):
        make(src)


def test_u909_riquadri_con_titolo_localizzato(src):
    write(src, "it", "uno", page("T", "::: warning\nAttento **qui**.\n:::\n\n::: tip\nUtile.\n:::\n"))
    write(src, "en", "uno", page("T", "::: warning\nCareful.\n:::\n"))
    files = make(src)
    assert '<aside class="box box-warning"><p class="box-title">Attenzione</p>' in files["it/uno.html"]
    assert "Attento <strong>qui</strong>." in files["it/uno.html"]
    assert 'box-tip"><p class="box-title">Suggerimento' in files["it/uno.html"]
    assert 'box-warning"><p class="box-title">Warning' in files["en/uno.html"]


def test_u910_riquadro_sconosciuto_non_chiuso_o_con_titoli(src):
    for body, rx in (
        ("::: extra\nx\n:::\n", "sconosciuto"),
        ("::: note\nx\n", "non chiuso"),
        ("::: note\n## H {#h}\n:::\n", "intestazioni"),
    ):
        write(src, "it", "uno", page("T", body))
        with pytest.raises(bd.DocError, match=rx):
            make(src)


def test_u911_schede_con_prima_selezionata_e_le_altre_nascoste(src):
    write(src, "it", "uno", page("T", "::: tabs\n=== Windows\nwin\n=== macOS\nmac\n=== Linux\nlin\n:::\n"))
    html = make(src)["it/uno.html"]
    assert html.count('role="tab"') == 3
    assert 'data-tab="Windows" aria-selected="true"' in html
    assert 'data-tab="macOS" aria-selected' not in html
    assert '<div class="tab-panel" role="tabpanel" data-tab="Windows">' in html
    assert 'data-tab="Linux" hidden>' in html
    write(src, "it", "uno", page("T", "::: tabs\ntesto prima\n=== A\nx\n:::\n"))
    with pytest.raises(bd.DocError, match="prima della prima scheda"):
        make(src)
    write(src, "it", "uno", page("T", "::: tabs\n:::\n"))
    with pytest.raises(bd.DocError, match="senza schede"):
        make(src)


def test_u912_codice_escapato_con_pulsante_copia_e_senza_html_grezzo(src):
    write(src, "it", "uno", page("T", "```bash\necho \"<b>\" # nota\n```\n\n<script>alert(1)</script>\n"))
    html = make(src)["it/uno.html"]
    assert '<button type="button" class="copy" data-copied="Copiato">Copia</button>' in html
    assert "&lt;b&gt;" in html and "<b>" not in html
    assert '<span class="t-c"> # nota</span>' in html
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html


def test_u913_il_blocco_dentro_un_fence_non_apre_un_riquadro(src):
    write(src, "it", "uno", page("T", "```text\n::: note\nnon un riquadro\n:::\n```\n"))
    html = make(src)["it/uno.html"]
    assert "box-note" not in html
    assert "::: note" in html


def test_u914_mermaid_usa_lo_svg_precalcolato_o_fallisce(src):
    write(src, "it", "uno", page("T", f"```mermaid\n{MERMAID}\n```\n"))
    with pytest.raises(bd.DocError, match="senza SVG"):
        make(src)
    digest = hashlib.sha1(MERMAID.encode()).hexdigest()[:12]
    (src / "_diagrams").mkdir()
    (src / "_diagrams" / f"{digest}.svg").write_text('<svg id="d"></svg>\n', encoding="utf-8")
    html = make(src)["it/uno.html"]
    assert '<figure class="diagram"><svg id="d"></svg></figure>' in html
    assert "mermaid" not in html


def test_u915_link_md_diventano_html_con_ancora_e_gli_esterni_restano(src):
    write(src, "it", "uno", page("T", "Vai a [due](due.md#sez-a), [qui](#sez-a) e [web](https://example.org/x).\n"))
    html = make(src)["it/uno.html"]
    assert '<a href="due.html#sez-a">due</a>' in html
    assert '<a href="#sez-a">qui</a>' in html
    assert 'href="https://example.org/x" rel="noopener" class="external"' in html


def test_u916_immagini_solo_da_assets_e_copiate(src):
    (src / "assets").mkdir()
    (src / "assets" / "shot.png").write_bytes(b"\x89PNG")
    write(src, "it", "uno", page("T", "![alt](assets/shot.png)\n"))
    files = make(src)
    assert 'src="../assets/img/shot.png"' in files["it/uno.html"]
    assert files["assets/img/shot.png"] == b"\x89PNG"
    for bad, rx in (("assets/manca.png", "mancante"), ("https://example.org/a.png", "non ammessa"), ("../x.png", "non ammessa")):
        write(src, "it", "uno", page("T", f"![a]({bad})\n"))
        with pytest.raises(bd.DocError, match=rx):
            make(src)


def test_u917_nessuna_risorsa_esterna_nelle_pagine(src):
    for name, text in make(src).items():
        if name.endswith(".html"):
            assert "http://" not in text and "https://" not in text, name
            assert " src=\"http" not in text and "<link rel=\"stylesheet\" href=\"http" not in text


def test_u918_due_build_sono_identiche_senza_ritorni_a_capo_windows(src):
    a, b = make(src), make(src)
    assert a == b
    for name, text in a.items():
        if isinstance(text, str):
            assert "\r" not in text, name


def test_u919_navigazione_precedente_successivo_e_bordi(src):
    files = make(src)
    first, mid, last = files["it/uno.html"], files["it/due.html"], files["it/tre.html"]
    assert 'rel="prev"' not in first and 'rel="next" href="due.html"' in first
    assert 'rel="prev" href="uno.html"' in mid and 'rel="next" href="tre.html"' in mid
    assert 'rel="next"' not in last and 'rel="prev" href="due.html"' in last
    assert '<a href="due.html" aria-current="page">Pagina due it</a>' in mid
    assert '<a href="panoramica.html">Guide</a> › <span>Pagina due it</span>' in mid


def test_u920_selettore_lingua_punta_alla_stessa_pagina_dell_altra_lingua(src):
    files = make(src)
    assert 'id="lang-switch" href="../en/due.html"' in files["it/due.html"]
    assert 'id="lang-switch" href="../it/due.html"' in files["en/due.html"]
    assert '<html lang="en">' in files["en/uno.html"]
    assert "Search the guides" in files["en/uno.html"] and "Cerca nelle guide" in files["it/uno.html"]


def test_u921_indice_di_ricerca_per_sezione_senza_codice_e_ordinato(src):
    write(src, "it", "uno", page("T", "```bash\nTOKEN_SEGRETO=1\n```\n\nTesto con `inline`.\n"))
    files = make(src)
    entries = json.loads(files["it/search-index.json"])
    assert [(e["p"], e["a"]) for e in entries] == [(p, a) for p in PAGES for a in ("sez-a", "sez-a-dettaglio")]
    assert entries[0]["t"] == "T" and entries[0]["s"] == "Sezione A"
    assert "Testo A." in entries[0]["x"]
    assert "TOKEN_SEGRETO" not in files["it/search-index.json"]
    assert "inline" in entries[1]["x"]
    assert files["it/search-index.js"] == "window.LIMET_INDEX=" + files["it/search-index.json"].strip() + ";\n"


def test_u922_il_testo_dei_riquadri_e_delle_schede_entra_nella_ricerca(src):
    write(src, "it", "uno", page("T", "::: note\nparolachiave nel riquadro\n:::\n\n::: tabs\n=== Windows\nparolascheda\n:::\n"))
    text = make(src)["it/search-index.json"]
    assert "parolachiave" in text and "parolascheda" in text


def test_u923_check_segnala_mancante_diverso_e_in_piu(src, tmp_path):
    out = tmp_path / "out"
    files = make(src)
    assert bd.diff(files, out) and all(p.startswith("mancante") for p in bd.diff(files, out))
    bd.write(files, out)
    assert bd.diff(files, out) == []
    (out / "it" / "uno.html").write_text("x", encoding="utf-8")
    (out / "it" / "extra.html").write_text("x", encoding="utf-8")
    assert sorted(bd.diff(files, out)) == ["diverso: it/uno.html", "in più: it/extra.html"]


def test_u924_la_write_non_lascia_file_vecchi(src, tmp_path):
    out = tmp_path / "out"
    (out / "it").mkdir(parents=True)
    (out / "it" / "vecchia.html").write_text("x", encoding="utf-8")
    bd.write(make(src), out)
    assert not (out / "it" / "vecchia.html").exists()
    assert (out / "it" / "uno.html").is_file() and (out / "assets" / "docs.css").is_file()


def manual_fixture(tmp_path: Path):
    src = tmp_path / "src"
    folder = src / "it" / "manuale"
    folder.mkdir(parents=True)
    (folder / "index.md").write_text(
        "# Manuale\n\n## Intro {#intro}\n\n"
        "Vai a [uno](uno.md#uno-a) e alla [guida](../installazione.md#guida-a).\n"
        "![shot](assets/shot.png)\n![nested](assets/nested/mark.png)\n",
        encoding="utf-8",
    )
    (folder / "uno.md").write_text(
        "# Uno\n\n## Parte {#uno-a}\n\nContenuto.\n",
        encoding="utf-8",
    )
    (src / "it").mkdir(exist_ok=True)
    (src / "it" / "installazione.md").write_text(
        "# Installazione\n\n## Guida {#guida-a}\n\nContenuto guida.\n",
        encoding="utf-8",
    )
    (folder / "assets").mkdir()
    (folder / "assets" / "shot.png").write_bytes(b"\x89PNG")
    (folder / "assets" / "nested").mkdir()
    (folder / "assets" / "nested" / "mark.png").write_bytes(b"\x89MARK")
    return src


def manual_book() -> bd.Book:
    return bd.Book("manuale", ("it",), MANUAL, "index", "manuale")


def test_u964_book_manuale_genera_html_statico_e_fragment_spa(tmp_path):
    assert bd.MANUAL_PAGES == MANUAL_PAGES
    assert bd.MANUAL_BOOK.source_dir == "manuale"
    assert bd.MANUAL_BOOK.langs == bd.LANGS
    assert bd.MANUAL_BOOK.page_dir(Path("/docs-src"), "it") == Path("/docs-src/it/manuale")
    files = bd.build_book(manual_book(), manual_fixture(tmp_path))

    html = files["it/manuale/index.html"]
    fragment = json.loads(files["fragments/manuale/it/index.json"])
    assert '<link rel="stylesheet" href="../../assets/docs.css">' in html
    assert '<script src="../../assets/docs.js"></script>' in html
    assert 'href="index.html">LIMET2 <span>Manuale</span>' in html
    assert 'id="lang-switch"' not in html
    assert 'href="uno.html#uno-a"' in html
    assert 'href="../installazione.html#guida-a"' in html
    assert 'src="../../assets/manuale/img/shot.png"' in html
    assert files["assets/manuale/img/shot.png"] == b"\x89PNG"
    assert 'src="../../assets/manuale/img/nested/mark.png"' in html
    assert files["assets/manuale/img/nested/mark.png"] == b"\x89MARK"

    assert fragment["title"] == "Manuale"
    assert fragment["anchors"] == ["intro", "top"]
    assert fragment["toc"][0] == {"level": 2, "anchor": "intro", "title": "Intro"}
    assert "#/manuale/uno?lingua=it&amp;ancora=uno-a" in fragment["html"]
    assert "#/documentazione/guide/installazione?lingua=it&amp;ancora=guida-a" in fragment["html"]
    assert "/guide/assets/manuale/img/shot.png" in fragment["html"]
    assert "/guide/assets/manuale/img/nested/mark.png" in fragment["html"]
    assert "lang-switch" not in fragment["html"]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node non disponibile")
def test_u964b_script_condiviso_si_avvia_senza_lang_switch(tmp_path):
    files = bd.build_book(manual_book(), manual_fixture(tmp_path))
    assert 'id="lang-switch"' not in files["it/manuale/index.html"]
    script = (
        "const fs=require('fs'),vm=require('vm');"
        "const noop=()=>{};"
        "const input={value:'',dataset:{empty:'none'},addEventListener:noop};"
        "const list={hidden:false,textContent:'',style:{},appendChild:noop};"
        "const print={addEventListener:noop};"
        "const back={hidden:false};"
        "const document={body:{dataset:{lang:'it'}},documentElement:{},"
        "querySelectorAll:()=>[],addEventListener:noop,"
        "getElementById:(id)=>({q:input,results:list,print, 'to-dashboard':back}[id]||null),"
        "createElement:()=>({})};"
        "const context={document,window:{LIMET_INDEX:[],location:{protocol:'http:',hash:''},"
        "addEventListener:noop,print:noop,isSecureContext:false},location:{protocol:'http:',hash:''},"
        "navigator:{},localStorage:{getItem:()=>null,setItem:noop},setTimeout:noop,console};"
        "vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),context);"
        "console.log('ok');"
    )
    result = subprocess.run(
        ["node", "-e", script, str(bd.TOOLS / "docs.js")],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0 and result.stdout.strip() == "ok", result.stderr


def test_u965_write_e_diff_manuale_non_cancellano_o_denunciano_le_guide(tmp_path):
    files = bd.build_book(manual_book(), manual_fixture(tmp_path))
    out = tmp_path / "out"
    (out / "it").mkdir(parents=True)
    (out / "assets").mkdir()
    (out / "fragments" / "guide" / "it").mkdir(parents=True)
    guide_html = out / "it" / "panoramica.html"
    guide_css = out / "assets" / "docs.css"
    guide_fragment = out / "fragments" / "guide" / "it" / "panoramica.json"
    guide_html.write_text("GUIDE", encoding="utf-8")
    guide_css.write_text("CSS", encoding="utf-8")
    guide_fragment.write_text("FRAGMENT", encoding="utf-8")
    stale = out / "it" / "manuale" / "stale.html"
    stale.parent.mkdir(parents=True)
    stale.write_text("STALE", encoding="utf-8")

    bd.write(files, out, books=(manual_book(),))
    assert guide_html.read_text(encoding="utf-8") == "GUIDE"
    assert guide_css.read_text(encoding="utf-8") == "CSS"
    assert guide_fragment.read_text(encoding="utf-8") == "FRAGMENT"
    assert not stale.exists()
    assert bd.diff(files, out, books=(manual_book(),)) == []

    extra = out / "it" / "manuale" / "extra.html"
    extra.write_text("EXTRA", encoding="utf-8")
    guide_extra = out / "it" / "extra.html"
    guide_extra.write_text("GUIDE EXTRA", encoding="utf-8")
    assert bd.diff(files, out, books=(manual_book(),)) == [
        "in più: it/manuale/extra.html"
    ]
    assert bd._book_owns("en/manuale/index.html", bd.MANUAL_BOOK)
    assert bd._book_owns("fragments/manuale/en/index.json", bd.MANUAL_BOOK)

    # Check the reverse ownership direction with a small custom guide book.
    guide_book = bd.Book("guide", ("it",), PAGES, "uno")
    guide_src = tmp_path / "guide-src"
    (guide_src / "it").mkdir(parents=True)
    for slug in PAGES:
        (guide_src / "it" / f"{slug}.md").write_text(page(f"{slug} IT"), encoding="utf-8")
    guide_files = bd.build_book(guide_book, guide_src)
    manual_sentinel = out / "it" / "manuale" / "sentinel.json"
    manual_sentinel.write_text("MANUAL", encoding="utf-8")
    bd.write(guide_files, out, books=(guide_book,))
    assert manual_sentinel.read_text(encoding="utf-8") == "MANUAL"
    assert bd.diff(guide_files, out, books=(guide_book,)) == []


def test_u966_fragment_blocca_event_handler_e_url_non_ammessa(tmp_path):
    src = manual_fixture(tmp_path)
    index = src / "it" / "manuale" / "index.md"
    index.write_text("# Manuale\n\n[bad](download.exe)\n", encoding="utf-8")
    with pytest.raises(bd.DocError, match="link relativo non ammesso"):
        bd.build_book(manual_book(), src)

    unsafe = bd.Page(
        "index",
        "Manuale",
        '<p><a href="javascript:alert(1)">bad</a></p>',
        [],
        [],
        set(),
        [],
        [],
    )
    with pytest.raises(bd.DocError, match="URL non ammessa"):
        bd._fragment(unsafe)

    svg = "<svg onload=\"alert(1)\"><path /></svg>"
    digest = hashlib.sha1(MERMAID.encode()).hexdigest()[:12]
    diagrams = src / "_diagrams"
    diagrams.mkdir()
    (diagrams / f"{digest}.svg").write_text(svg, encoding="utf-8")
    index.write_text(f"# Manuale\n\n```mermaid\n{MERMAID}\n```\n", encoding="utf-8")
    with pytest.raises(bd.DocError, match="HTML fragment non ammesso"):
        bd.build_book(manual_book(), src)


def test_u967_link_e_ancora_rotti_bloccano_il_book(tmp_path):
    src = manual_fixture(tmp_path)
    index = src / "it" / "manuale" / "index.md"
    index.write_text("# Manuale\n\n[bad](manca.md)\n", encoding="utf-8")
    with pytest.raises(bd.DocError, match="pagina o libro sconosciuto"):
        bd.build_book(manual_book(), src)

    index.write_text("# Manuale\n\n[bad](uno.md#non-esiste)\n", encoding="utf-8")
    with pytest.raises(bd.DocError, match="ancora mancante"):
        bd.build_book(manual_book(), src)
