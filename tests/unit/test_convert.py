"""Document conversion (T23: U140…U145 and friends)."""

import os
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

import pytest

from limet2 import convert
from limet2.convert import ConvertError, candidates, is_excluded, target_dir, to_markdown

SLUG = "prova"
PAROLE = "uno due tre quattro cinque sei sette"


def png_minimo(colore: int = 200) -> bytes:
    def pezzo(tipo: bytes, dati: bytes) -> bytes:
        corpo = tipo + dati
        return struct.pack(">I", len(dati)) + corpo + struct.pack(">I", zlib.crc32(corpo))

    riga = b"\x00" + bytes([colore, colore, colore]) * 2
    return (
        b"\x89PNG\r\n\x1a\n"
        + pezzo(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0))
        + pezzo(b"IDAT", zlib.compress(riga * 2))
        + pezzo(b"IEND", b"")
    )


def pdf_minimo(pagine: list[str]) -> bytes:
    """A valid PDF with one text line per page ('' gives a blank page)."""
    oggetti: list[bytes] = []
    primo_figlio = 4
    kids = " ".join(f"{primo_figlio + 2 * i} 0 R" for i in range(len(pagine)))
    oggetti.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    oggetti.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pagine)} >>".encode())
    oggetti.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, testo in enumerate(pagine):
        contenuto = f"BT /F1 12 Tf 50 700 Td ({testo}) Tj ET".encode() if testo else b""
        oggetti.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Contents {primo_figlio + 2 * i + 1} 0 R "
            f"/Resources << /Font << /F1 3 0 R >> >> >>".encode()
        )
        oggetti.append(b"<< /Length %d >>\nstream\n" % len(contenuto) + contenuto + b"\nendstream")
    uscita = bytearray(b"%PDF-1.4\n")
    offset = []
    for n, corpo in enumerate(oggetti, 1):
        offset.append(len(uscita))
        uscita += f"{n} 0 obj\n".encode() + corpo + b"\nendobj\n"
    xref = len(uscita)
    uscita += f"xref\n0 {len(oggetti) + 1}\n0000000000 65535 f \n".encode()
    for o in offset:
        uscita += f"{o:010d} 00000 n \n".encode()
    uscita += f"trailer\n<< /Size {len(oggetti) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(uscita)


def inserisci_istruzione(percorso: Path, membro: str, segnaposto: str, testo: str) -> None:
    """Replace a placeholder inside one member of an EPUB: ebooklib on Linux drops nav.xhtml when the chapter holds a PI."""
    with zipfile.ZipFile(percorso) as z:
        voci = [(i, z.read(i.filename)) for i in z.infolist()]
    sostituito = False
    with zipfile.ZipFile(percorso, "w", zipfile.ZIP_DEFLATED) as z:
        for info, dati in voci:
            if info.filename == membro:
                assert segnaposto.encode() in dati
                dati = dati.replace(segnaposto.encode(), testo.encode())
                sostituito = True
            z.writestr(info, dati, compress_type=zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED)
    assert sostituito


def epub_minimo(percorso: Path, immagine: bytes | None = None, src: str | None = None) -> None:
    from ebooklib import epub

    src = src or ("img/pic.png" if immagine else None)
    libro = epub.EpubBook()
    libro.set_identifier("id-prova")
    libro.set_title("Libro di prova")
    libro.set_language("it")
    capitoli = []
    for n, titolo in enumerate(["Capitolo uno", "Capitolo due"], 1):
        cap = epub.EpubHtml(title=titolo, file_name=f"cap{n}.xhtml", lang="it")
        extra = f'<img src="{src}" alt="schema"/>' if src and n == 1 else ""
        cap.content = f"<h1>{titolo}</h1><p>Testo del {titolo}.</p>{extra}"
        libro.add_item(cap)
        capitoli.append(cap)
    if immagine:
        libro.add_item(epub.EpubItem(uid="pic", file_name="img/pic.png", media_type="image/png", content=immagine))
    libro.toc = tuple(capitoli)
    libro.add_item(epub.EpubNcx())
    libro.add_item(epub.EpubNav())
    libro.spine = ["nav", *capitoli]
    epub.write_epub(str(percorso), libro)


@pytest.fixture
def assets(tmp_path) -> Path:
    return tmp_path / "assets"


def file_in(cartella: Path) -> list[Path]:
    return [p for p in cartella.rglob("*") if p.is_file()] if cartella.exists() else []


# --- PR-05 -------------------------------------------------------------------------------


@pytest.mark.parametrize("nome", ["nota.md", "nota.txt"])
def test_markdown_identico(tmp_path, assets, nome):
    originale = "# Titolo\r\n\r\nUn paragrafo con àccenti.\n"
    (tmp_path / nome).write_bytes(originale.encode("utf-8"))
    r = to_markdown(tmp_path / nome, assets, SLUG, nome)
    assert r.text == originale and r.images == []
    assert (assets / SLUG / nome / "document.md").read_bytes() == originale.encode("utf-8")
    assert not (assets / SLUG / nome / "images").exists()


def test_testo_con_bom_e_cp1252(tmp_path, assets):
    (tmp_path / "a.md").write_bytes(b"\xef\xbb\xbfciao")
    (tmp_path / "b.txt").write_bytes("perché".encode("cp1252"))
    (tmp_path / "c.txt").write_bytes(b"x\x81y")  # byte undefined in cp1252: replaced, not an error
    assert to_markdown(tmp_path / "a.md", assets, SLUG, "a.md").text == "ciao"
    assert to_markdown(tmp_path / "b.txt", assets, SLUG, "b.txt").text == "perché"
    assert to_markdown(tmp_path / "c.txt", assets, SLUG, "c.txt").text.startswith("x")


def test_pdf_con_figura(tmp_path, assets):
    """A blank page becomes ``fig_0001.png`` and a link in its place; text pages stay text."""
    (tmp_path / "d.pdf").write_bytes(pdf_minimo([f"Prima pagina {PAROLE}", "", f"Terza pagina {PAROLE}"]))
    r = to_markdown(tmp_path / "d.pdf", assets, SLUG, "guide/d.pdf")
    assert r.images == ["fig_0001.png"]
    assert r.text.index("Prima pagina") < r.text.index("![fig_0001](images/fig_0001.png)") < r.text.index("Terza pagina")
    cartella = assets / SLUG / "guide" / "d.pdf"
    assert (cartella / "images" / "fig_0001.png").read_bytes().startswith(b"\x89PNG")
    assert (cartella / "document.md").read_text(encoding="utf-8") == r.text


def test_pdf_nomi_figure_in_ordine_di_pagina(tmp_path, assets):
    (tmp_path / "d.pdf").write_bytes(pdf_minimo(["", f"Testo {PAROLE}", "", ""]))
    r = to_markdown(tmp_path / "d.pdf", assets, SLUG, "d.pdf")
    assert r.images == ["fig_0001.png", "fig_0002.png", "fig_0003.png"]
    assert [m for m in convert.extract_image_names(r.text)] == r.images
    assert r.text.index("fig_0001") < r.text.index("Testo") < r.text.index("fig_0002") < r.text.index("fig_0003")


def test_pdf_solo_testo_senza_cartella_immagini(tmp_path, assets):
    (tmp_path / "d.pdf").write_bytes(pdf_minimo([f"Solo testo {PAROLE}"]))
    r = to_markdown(tmp_path / "d.pdf", assets, SLUG, "d.pdf")
    assert r.images == [] and "Solo testo" in r.text
    assert not (assets / SLUG / "d.pdf" / "images").exists()


def test_epub(tmp_path, assets):
    immagine = png_minimo()
    epub_minimo(tmp_path / "l.epub", immagine)
    r = to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    assert "# Capitolo uno" in r.text and "# Capitolo due" in r.text
    assert r.text.index("Capitolo uno") < r.text.index("Capitolo due")
    assert r.images == ["fig_0001.png"]
    assert "![schema](images/fig_0001.png)" in r.text
    assert (assets / SLUG / "l.epub" / "images" / "fig_0001.png").read_bytes() == immagine


@pytest.mark.parametrize("src", ["img/manca.png", "https://example.org/x.png", "data:image/png;base64,AAAA"])
def test_epub_immagine_assente_o_remota_non_ferma(tmp_path, assets, src):
    epub_minimo(tmp_path / "l.epub", src=src)
    r = to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    assert r.images == [] and "# Capitolo uno" in r.text
    assert not (assets / SLUG / "l.epub" / "images").exists()


def test_u413_epub_senza_residuo_xml_version(tmp_path, assets):
    epub_minimo(tmp_path / "l.epub", png_minimo())
    r = to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    assert "xml version" not in r.text and "<?" not in r.text and "?>" not in r.text


def test_u414_epub_il_resto_del_testo_non_cambia(tmp_path, assets):
    epub_minimo(tmp_path / "l.epub", png_minimo())
    r = to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    assert "# Capitolo uno" in r.text and "Testo del Capitolo uno." in r.text
    assert "# Capitolo due" in r.text and "Testo del Capitolo due." in r.text
    assert "![schema](images/fig_0001.png)" in r.text


def test_u415_epub_con_dichiarazione_dentro_al_corpo_e_testo_con_punti_interrogativi(tmp_path, assets):
    from ebooklib import epub

    libro = epub.EpubBook()
    libro.set_identifier("id")
    libro.set_title("T")
    libro.set_language("it")
    cap = epub.EpubHtml(title="C", file_name="c.xhtml", lang="it")
    cap.content = "<h1>Titolo</h1><p>Davvero? Sì SEGNAPOSTO e basta?</p>"
    libro.add_item(cap)
    libro.toc = (cap,)
    libro.add_item(epub.EpubNcx())
    libro.add_item(epub.EpubNav())
    libro.spine = ["nav", cap]
    epub.write_epub(str(tmp_path / "l.epub"), libro)
    inserisci_istruzione(tmp_path / "l.epub", "EPUB/c.xhtml", "SEGNAPOSTO", "<?pi dati?>")
    r = to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    assert "Davvero?" in r.text and "e basta?" in r.text
    assert "dati" not in r.text and "<?" not in r.text


def test_estensione_non_supportata(tmp_path, assets):
    (tmp_path / "x.xyz").write_text("a")
    with pytest.raises(ConvertError, match="non supportato"):
        to_markdown(tmp_path / "x.xyz", assets, SLUG, "x.xyz")
    assert file_in(assets) == []


@pytest.mark.parametrize("nome, contenuto", [("rotto.pdf", b"%PDF-1.4 non e' un pdf"), ("rotto.epub", b"non uno zip")])
def test_pdf_corrotto_nessun_parziale(tmp_path, assets, nome, contenuto):
    (tmp_path / nome).write_bytes(contenuto)
    with pytest.raises(ConvertError, match="non convertibile"):
        to_markdown(tmp_path / nome, assets, SLUG, nome)
    assert file_in(assets) == []
    assert not (assets / SLUG).exists()


def test_fallimento_lascia_intatta_la_versione_precedente(tmp_path, assets):
    (tmp_path / "d.pdf").write_bytes(pdf_minimo([f"Buono {PAROLE}"]))
    to_markdown(tmp_path / "d.pdf", assets, SLUG, "d.pdf")
    (tmp_path / "d.pdf").write_bytes(b"rotto")
    with pytest.raises(ConvertError):
        to_markdown(tmp_path / "d.pdf", assets, SLUG, "d.pdf")
    assert "Buono" in (assets / SLUG / "d.pdf" / "document.md").read_text(encoding="utf-8")
    assert [p.name for p in (assets / SLUG).iterdir()] == ["d.pdf"]


def test_riconversione_sostituisce_le_immagini_vecchie(tmp_path, assets):
    epub_minimo(tmp_path / "l.epub", png_minimo())
    to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    epub_minimo(tmp_path / "l.epub")
    to_markdown(tmp_path / "l.epub", assets, SLUG, "l.epub")
    assert not (assets / SLUG / "l.epub" / "images").exists()


def test_obsidian_e_templates_esclusi(tmp_path):
    for rel in ["a.md", "sub/b.pdf", ".obsidian/c.md", "x/_templates/t.md", "_templates/u.txt", "d.xyz", "sub/e.HTML"]:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
    trovati = [p.relative_to(tmp_path).as_posix() for p in candidates(tmp_path)]
    assert trovati == ["a.md", "sub/b.pdf", "sub/e.HTML"]
    assert is_excluded(".obsidian/c.md") and is_excluded("x\\_templates\\t.md") and not is_excluded("a/b.md")


def test_candidates_di_un_file_solo(tmp_path):
    (tmp_path / "a.md").write_text("x")
    (tmp_path / "b.xyz").write_text("x")
    assert candidates(tmp_path / "a.md") == [tmp_path / "a.md"]
    assert candidates(tmp_path / "b.xyz") == []


def test_radice_dentro_templates_non_esclude_i_file(tmp_path):
    radice = tmp_path / "_templates"
    radice.mkdir()
    (radice / "a.md").write_text("x")
    assert candidates(radice) == [radice / "a.md"]


def test_html_con_markitdown(tmp_path, assets):
    (tmp_path / "p.html").write_text("<html><body><h1>Titolo prova</h1><p>Corpo.</p></body></html>", encoding="utf-8")
    r = to_markdown(tmp_path / "p.html", assets, SLUG, "p.html")
    assert "Titolo prova" in r.text and r.images == []


@pytest.mark.parametrize("nome", ["a.docx", "a.xlsx", "a.pptx", "a.htm"])
def test_formati_office_passano_da_markitdown(tmp_path, assets, monkeypatch, nome):
    chiamate = []

    class Finto:
        def convert(self, percorso):
            chiamate.append(Path(percorso).name)
            return type("R", (), {"text_content": "# Da Office"})()

    monkeypatch.setattr(convert, "_markitdown", Finto())
    (tmp_path / nome).write_bytes(b"x")
    assert to_markdown(tmp_path / nome, assets, SLUG, nome).text == "# Da Office"
    assert chiamate == [nome]


def test_librerie_pesanti_solo_a_richiesta():
    codice = (
        "import sys; import limet2.convert; "
        "bad = [m for m in ('pypdfium2', 'ebooklib', 'markitdown', 'markdownify', 'bs4') if m in sys.modules]; "
        "print(bad)"
    )
    lib = str(Path(convert.__file__).resolve().parent.parent)
    uscita = subprocess.run(
        [sys.executable, "-c", codice],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "PYTHONPATH": lib},
    )
    assert uscita.stdout.strip() == "[]"


@pytest.mark.parametrize("source", ["../fuori.md", "/assoluto.md", "C:/x.md", ""])
def test_source_non_valido(tmp_path, assets, source):
    (tmp_path / "a.md").write_text("x")
    with pytest.raises(ConvertError, match="non valido"):
        to_markdown(tmp_path / "a.md", assets, SLUG, source)
    assert file_in(tmp_path / "assets") == []


def test_target_dir_usa_la_source_intera(tmp_path):
    """``a.md`` and ``a.pdf`` do not share a folder."""
    assert target_dir(tmp_path, "s", "x/a.md") != target_dir(tmp_path, "s", "x/a.pdf")
    assert target_dir(tmp_path, "s", "x\\a.md") == tmp_path / "s" / "x" / "a.md"
