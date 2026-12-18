"""Documents to Markdown, with their images (PR-05).

``to_markdown`` writes ``<assets>/<slug>/<source>/document.md`` and, when the document has
figures, ``<assets>/<slug>/<source>/images/fig_NNNN.<ext>``. The text refers to them with
relative links (``![fig_0001](images/fig_0001.png)``); ingest turns those into paths and URLs.

The heavy libraries (``pypdfium2``, ``ebooklib``, ``markdownify``, ``markitdown``) are imported
only when a document of that format is converted. The conversion happens in a staging folder
that replaces the target only when it succeeds, so a corrupt file leaves nothing in ``assets``.
"""

from __future__ import annotations

import os
import posixpath
import re
import shutil
import uuid
import warnings
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

TEXT_EXTENSIONS = frozenset({".md", ".txt"})
MARKITDOWN_EXTENSIONS = frozenset({".docx", ".xlsx", ".pptx", ".html", ".htm"})
SUPPORTED = TEXT_EXTENSIONS | MARKITDOWN_EXTENSIONS | {".pdf", ".epub"}
EXCLUDED_PARTS = frozenset({".obsidian", "_templates"})

PDF_DPI = 150
PDF_MIN_WORDS = 3
PDF_THREADS = 4

# EPUB media-type -> file extension.
_MIME_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
    "image/tiff": ".tiff",
}

_IMG_LINK_RE = re.compile(r"!\[[^\]]*\]\(images/([^)\s]+)\)")

_markitdown = None


class ConvertError(Exception):
    """A document that cannot be converted. The ingest skips it and goes on."""


@dataclass(frozen=True)
class ConvertResult:
    text: str
    images: list[str] = field(default_factory=list)  # file names under ``images/``


def is_excluded(relative: str | Path) -> bool:
    """True for anything under ``.obsidian`` or ``_templates`` (PR-05)."""
    parts = PurePosixPath(str(relative).replace("\\", "/")).parts
    return any(part in EXCLUDED_PARTS for part in parts)


def candidates(root: str | Path) -> list[Path]:
    """Supported files to index under ``root`` (or ``root`` itself if it is a file), in stable order."""
    root = Path(root)
    if root.is_file():
        return [root] if root.suffix.lower() in SUPPORTED else []
    found = []
    for path in root.rglob("*"):
        if path.suffix.lower() not in SUPPORTED or not path.is_file():
            continue
        if is_excluded(path.relative_to(root)):
            continue
        found.append(path)
    return sorted(found, key=lambda p: p.relative_to(root).as_posix())


def target_dir(assets_dir: str | Path, slug: str, source: str) -> Path:
    """``<assets>/<slug>/<source>``: the folder of one document (``source`` keeps its extension)."""
    parts = PurePosixPath(source.replace("\\", "/")).parts
    if not parts or PurePosixPath(source).is_absolute() or ".." in parts or ":" in parts[0]:
        raise ConvertError(f"percorso sorgente non valido: {source}")
    return Path(assets_dir, slug, *parts)


def extract_image_names(markdown: str) -> list[str]:
    """Image names referenced by the text, in order of appearance."""
    return _IMG_LINK_RE.findall(markdown)


def to_markdown(path: str | Path, assets_dir: str | Path, slug: str, source: str) -> ConvertResult:
    """Convert ``path`` and store ``document.md`` and the images under ``assets_dir`` (see the module docstring)."""
    path = Path(path)
    extension = path.suffix.lower()
    if extension not in SUPPORTED:
        raise ConvertError(f"formato non supportato: {extension or path.name}")
    target = target_dir(assets_dir, slug, source)
    slug_dir = Path(assets_dir, slug)
    staging = slug_dir / f".staging-{uuid.uuid4().hex[:8]}"
    try:
        staging.mkdir(parents=True)
        result = _convert(path, extension, staging / "images")
        (staging / "document.md").write_text(result.text, encoding="utf-8", newline="")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        os.replace(staging, target)
        return result
    except ConvertError:
        raise
    except Exception as e:
        raise ConvertError(f"{path.name}: non convertibile ({type(e).__name__}: {e})") from None
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        try:
            slug_dir.rmdir()  # only if it is empty: nothing partial is left behind
        except OSError:
            pass


def _convert(path: Path, extension: str, images_dir: Path) -> ConvertResult:
    if extension in TEXT_EXTENSIONS:
        return ConvertResult(_read_text(path))
    if extension == ".pdf":
        return _pdf(path, images_dir)
    if extension == ".epub":
        return _epub(path, images_dir)
    return ConvertResult(_markitdown_text(path))


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _markitdown_text(path: Path) -> str:
    global _markitdown
    if _markitdown is None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # pydub warns about a missing ffmpeg on import
            from markitdown import MarkItDown

            _markitdown = MarkItDown()
    return _markitdown.convert(str(path)).text_content or ""


def _figure_name(counter: int, extension: str) -> str:
    return f"fig_{counter:04d}{extension}"


def _pdf(path: Path, images_dir: Path) -> ConvertResult:
    import pypdfium2 as pdfium

    images: list[str] = []
    pages: list[str] = []
    pdf = pdfium.PdfDocument(str(path))
    try:
        with ThreadPoolExecutor(max_workers=PDF_THREADS) as pool:
            saves = []
            for index in range(len(pdf)):
                page = pdf[index]
                try:
                    text = _page_text(page)
                    if len(text.split()) >= PDF_MIN_WORDS:
                        pages.append(text)
                        continue
                    # Pages with (almost) no text are charts or scans: keep them as an image.
                    # PDFium is not thread-safe, so the page is drawn here and only the PNG
                    # encoding goes to the pool.
                    try:
                        picture = page.render(scale=PDF_DPI / 72).to_pil()
                    except Exception:
                        if text:
                            pages.append(text)
                        continue
                finally:
                    page.close()
                name = _figure_name(len(images) + 1, ".png")
                images.append(name)
                images_dir.mkdir(parents=True, exist_ok=True)
                saves.append(pool.submit(picture.save, str(images_dir / name)))
                pages.append(f"![{name[:-4]}](images/{name})")
            for save in saves:
                save.result()
    finally:
        pdf.close()
    return ConvertResult("\n\n".join(p for p in pages if p).strip(), images)


def _page_text(page) -> str:
    try:
        textpage = page.get_textpage()
        try:
            return (textpage.get_text_range() or "").strip()
        finally:
            textpage.close()
    except Exception:
        return ""


def _resolve_href(document: str, src: str) -> str:
    """The EPUB-internal href of ``src`` as seen from ``document`` ('' for remote or inline images)."""
    if not src or src.startswith(("data:", "http:", "https:")):
        return ""
    base = posixpath.dirname(document)
    return posixpath.normpath(posixpath.join(base, src)) if base else src


def _epub(path: Path, images_dir: Path) -> ConvertResult:
    import ebooklib
    from bs4 import BeautifulSoup
    from bs4.element import ProcessingInstruction
    from ebooklib import epub
    from markdownify import markdownify

    images: list[str] = []
    chapters: list[str] = []
    book = epub.read_epub(str(path), options={"ignore_ncx": True})
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        try:
            html = item.get_content().decode("utf-8")
        except Exception:
            continue
        soup = BeautifulSoup(html, "html.parser")
        # the XML declaration and other processing instructions would come out as plain text (CL-11)
        for node in soup.find_all(string=lambda s: isinstance(s, ProcessingInstruction)):
            node.extract()
        for tag in soup.find_all(["img", "image"]):
            href = _resolve_href(item.get_name() or "", tag.get("src") or tag.get("xlink:href") or "")
            image = book.get_item_with_href(href) if href else None
            data = image.get_content() if image is not None else b""
            if not data:
                continue
            extension = _MIME_EXT.get(image.media_type or "", Path(href).suffix.lower() or ".png")
            name = _figure_name(len(images) + 1, extension)
            images_dir.mkdir(parents=True, exist_ok=True)
            (images_dir / name).write_bytes(data)
            images.append(name)
            tag["href" if tag.name == "image" else "src"] = f"images/{name}"
        chapter = markdownify(str(soup), heading_style="ATX").strip()
        if chapter:
            chapters.append(chapter)
    return ConvertResult("\n\n".join(chapters).strip(), images)
