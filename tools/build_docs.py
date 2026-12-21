"""Build the guide and manual documentation (development tool, never shipped).

Markdown dialect on top of CommonMark (markdown-it-py):
  * ``## Title {#anchor}``  explicit, language-independent anchors (required on h2/h3);
  * ``::: note|tip|warning|danger`` ... ``:::``  call-out boxes;
  * ``::: tabs`` with ``=== Windows`` / ``=== macOS`` / ``=== Linux`` separators, ``:::`` to close;
  * ```` ```mermaid ```` blocks are replaced by the pre-rendered SVG in ``docs-src/_diagrams/<sha1[:12]>.svg``
    (made by ``tools/render_diagrams.py``); a missing SVG is a build error.

Usage: ``python tools/build_docs.py [--book guide|manuale|all] [--check]``.
``--check`` writes nothing and exits 1 when the selected book differs from the
committed output (CI, TST-15/TST-27).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs-src"
OUT = ROOT / "plugins" / "limet2-copilot" / "docs" / "html"
TOOLS = Path(__file__).resolve().parent

LANGS = ("it", "en")
PAGES = (
    "panoramica", "installazione", "primo-avvio", "dashboard", "impostazioni", "project-init", "workflow",
    "riferimento-comandi", "repository-remoti", "vscode", "risoluzione-problemi", "faq", "note-di-rilascio",
)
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
PLAYGROUND_MARKER = "<!-- PLAYGROUND_EXERCISES -->"
EXERCISES = (
    ROOT
    / "plugins"
    / "limet2-copilot"
    / "playground"
    / "exercises.json"
)

UI = {
    "it": {
        "search": "Cerca nelle guide", "no_results": "Nessun risultato", "copy": "Copia", "copied": "Copiato",
        "prev": "Precedente", "next": "Successivo", "dashboard": "Torna alla dashboard", "toc": "In questa pagina",
        "contents": "Guide", "print": "Stampa", "lang": "Lingua", "home": "Guide",
        "note": "Nota", "tip": "Suggerimento", "warning": "Attenzione", "danger": "Pericolo",
    },
    "en": {
        "search": "Search the guides", "no_results": "No results", "copy": "Copy", "copied": "Copied",
        "prev": "Previous", "next": "Next", "dashboard": "Back to the dashboard", "toc": "On this page",
        "contents": "Guides", "print": "Print", "lang": "Language", "home": "Guides",
        "note": "Note", "tip": "Tip", "warning": "Warning", "danger": "Danger",
    },
}
BOXES = ("note", "tip", "warning", "danger")
ANCHOR = re.compile(r"\s*\{#([a-z0-9][a-z0-9-]*)\}\s*$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
SELECTED = ' aria-selected="true"'
CURRENT = ' aria-current="page"'
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


class DocError(Exception):
    pass


@dataclass(frozen=True)
class Book:
    name: str
    langs: tuple[str, ...]
    pages: tuple[str, ...]
    home_slug: str
    source_dir: str = ""

    def page_dir(self, src: Path, lang: str) -> Path:
        base = Path(src) / lang
        return base / self.source_dir if self.source_dir else base

    def static_dir(self, lang: str) -> str:
        return f"{lang}/manuale" if self.name == "manuale" else lang

    def fragment_dir(self, lang: str) -> str:
        return f"fragments/{self.name}/{lang}"

    def asset_dir(self) -> str:
        return "assets/manuale/img" if self.name == "manuale" else "assets/img"

    def asset_prefix(self) -> str:
        return "../../assets/" if self.name == "manuale" else "../assets/"

    def image_prefix(self) -> str:
        return "../../assets/manuale/" if self.name == "manuale" else "../assets/"

    def fragment_href(self, lang: str, slug: str, anchor: str = "") -> str:
        if self.name == "manuale":
            route = f"#/manuale/{quote(slug)}?lingua={quote(lang)}"
        else:
            route = f"#/documentazione/guide/{quote(slug)}?lingua={quote(lang)}"
        if anchor:
            route += ("&" if "?" in route else "?") + f"ancora={quote(anchor)}"
        return route


GUIDE_BOOK = Book("guide", LANGS, PAGES, "panoramica")
MANUAL_BOOK = Book("manuale", LANGS, MANUAL_PAGES, "index", "manuale")
BOOKS = {"guide": GUIDE_BOOK, "manuale": MANUAL_BOOK}


@dataclass
class Page:
    slug: str
    title: str
    html: str
    toc: list[tuple[int, str, str]]  # (level, anchor, text)
    sections: list[dict]
    anchors: set[str]
    links: list[tuple[str, str]]  # legacy same-book targets for guide content tests
    resolved_links: list[tuple[str, str, str, str]]


@dataclass
class _Ctx:
    lang: str
    slug: str
    src: Path
    toc: list = field(default_factory=list)
    sections: list = field(default_factory=list)
    anchors: set = field(default_factory=set)
    links: list = field(default_factory=list)
    images: set = field(default_factory=set)
    resolved_links: list = field(default_factory=list)
    title: str = ""
    book: Book = GUIDE_BOOK
    source_file: Path | None = None
    fragment: bool = False
    books: tuple[Book, ...] = (GUIDE_BOOK,)


def _md() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": False}).enable("table")
    md.renderer.rules["fence"] = _render_fence
    return md


def _split_blocks(text: str) -> list[tuple]:
    """Split the source in ("md", text) / ("box", kind, text) / ("tabs", [(label, text)]) segments."""
    out: list[tuple] = []
    buf: list[str] = []
    lines = text.replace("\r\n", "\n").split("\n")
    fence = None
    i = 0

    def flush() -> None:
        if buf:
            out.append(("md", "\n".join(buf) + "\n"))
            buf.clear()

    while i < len(lines):
        line = lines[i]
        m = FENCE.match(line)
        if m:
            marker = m.group(1)[0]
            if fence is None:
                fence = marker
            elif fence == marker:
                fence = None
        if fence is None and line.startswith(":::") and line[3:].strip():
            kind = line[3:].strip()
            if kind not in BOXES and kind != "tabs":
                raise DocError(f"riga {i + 1}: riquadro sconosciuto «{kind}»")
            body: list[str] = []
            i += 1
            inner_fence = None
            while i < len(lines):
                inner = lines[i]
                fm = FENCE.match(inner)
                if fm:
                    inner_fence = None if inner_fence == fm.group(1)[0] else (inner_fence or fm.group(1)[0])
                if inner_fence is None and inner.strip() == ":::":
                    break
                body.append(inner)
                i += 1
            else:
                raise DocError(f"riquadro «{kind}» non chiuso")
            flush()
            if kind == "tabs":
                out.append(("tabs", _split_tabs(body)))
            else:
                out.append(("box", kind, "\n".join(body) + "\n"))
        else:
            buf.append(line)
        i += 1
    flush()
    return out


def _split_tabs(body: list[str]) -> list[tuple[str, str]]:
    tabs: list[tuple[str, list[str]]] = []
    for line in body:
        if line.startswith("==="):
            label = line[3:].strip()
            if not label:
                raise DocError("scheda senza etichetta")
            tabs.append((label, []))
        elif tabs:
            tabs[-1][1].append(line)
        elif line.strip():
            raise DocError("testo prima della prima scheda")
    if not tabs:
        raise DocError("riquadro tabs senza schede")
    return [(label, "\n".join(lines) + "\n") for label, lines in tabs]


_HIGHLIGHT = re.compile(
    r"(?P<c>(?:^|\s)#[^\n]*|//[^\n]*)|(?P<s>\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*')|(?P<f>(?<![\w-])--?[A-Za-z][\w-]*)|(?P<n>\b\d+\b)"
)


def _highlight(code: str) -> str:
    def paint(m: re.Match) -> str:
        kind = m.lastgroup
        return f'<span class="t-{kind}">{html.escape(m.group(0))}</span>'

    out, pos = [], 0
    for m in _HIGHLIGHT.finditer(code):
        out.append(html.escape(code[pos:m.start()]))
        out.append(paint(m))
        pos = m.end()
    out.append(html.escape(code[pos:]))
    return "".join(out)


def _render_fence(tokens, idx, options, env):
    tok = tokens[idx]
    lang = (tok.info or "").strip().split()[0] if tok.info and tok.info.strip() else ""
    ctx: _Ctx = env["ctx"]
    if lang == "mermaid":
        digest = hashlib.sha1(tok.content.strip().encode("utf-8")).hexdigest()[:12]
        svg = ctx.src / "_diagrams" / f"{digest}.svg"
        if not svg.is_file():
            raise DocError(f"diagramma Mermaid senza SVG ({digest}.svg): eseguire tools/render_diagrams.py")
        return f'<figure class="diagram">{svg.read_text(encoding="utf-8").strip()}</figure>\n'
    label = html.escape(UI[ctx.lang]["copy"])
    body = _highlight(tok.content) if lang else html.escape(tok.content)
    cls = f' class="language-{html.escape(lang)}"' if lang else ""
    return (
        f'<div class="code"><button type="button" class="copy" data-copied="{html.escape(UI[ctx.lang]["copied"])}">{label}</button>'
        f"<pre><code{cls}>{body}</code></pre></div>\n"
    )


def _plain(tok) -> str:
    out = []
    for ch in tok.children or []:
        if ch.type in ("text", "code_inline"):
            out.append(ch.content)
        elif ch.type in ("softbreak", "hardbreak"):
            out.append(" ")
    return "".join(out)


def _render_md(md: MarkdownIt, text: str, ctx: _Ctx, *, allow_headings: bool) -> str:
    env = {"ctx": ctx}
    tokens = md.parse(text, env)
    section = ctx.sections[-1] if ctx.sections else None
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            if not allow_headings:
                raise DocError("le intestazioni non sono ammesse dentro riquadri e schede")
            level = int(tok.tag[1])
            inline = tokens[i + 1]
            m = ANCHOR.search(inline.content)
            if m:
                inline.content = inline.content[: m.start()]
                if inline.children and inline.children[-1].type == "text":
                    inline.children[-1].content = ANCHOR.sub("", inline.children[-1].content)
                anchor = m.group(1)
            elif level == 1:
                anchor = "top"
            else:
                raise DocError(f"intestazione senza ancora esplicita: «{inline.content}»")
            if anchor in ctx.anchors:
                raise DocError(f"ancora duplicata: {anchor}")
            ctx.anchors.add(anchor)
            tok.attrSet("id", anchor)
            text_ = _plain(inline) or inline.content
            if level == 1:
                ctx.title = text_
            elif level <= 3:
                ctx.toc.append((level, anchor, text_))
                section = {"a": anchor, "s": text_, "x": []}
                ctx.sections.append(section)
            else:
                raise DocError("sono ammessi solo livelli 1-3")
        elif tok.type == "inline":
            if section is not None and not (i and tokens[i - 1].type == "heading_open"):
                section["x"].append(_plain(tok))
            for ch in tok.children or []:
                if ch.type == "link_open":
                    _fix_link(ch, ctx)
                elif ch.type == "image":
                    _fix_image(ch, ctx)
    return md.renderer.render(tokens, md.options, env)


def _book_for_source(ctx: _Ctx, target: Path) -> tuple[Book, str, str] | None:
    for book in ctx.books:
        for lang in book.langs:
            base = book.page_dir(ctx.src, lang).resolve()
            try:
                relative = target.resolve().relative_to(base)
            except ValueError:
                continue
            if len(relative.parts) == 1 and relative.suffix == ".md":
                slug = relative.stem
                if slug in book.pages:
                    return book, lang, slug
    return None


def _fix_link(tok, ctx: _Ctx) -> None:
    href = tok.attrGet("href") or ""
    if SCHEME.match(href):
        if not href.startswith(("http://", "https://", "mailto:")):
            raise DocError(f"schema URL non ammesso: {href}")
        tok.attrSet("rel", "noopener")
        tok.attrSet("class", "external")
        return
    path, _, frag = href.partition("#")
    target_book, target_lang, target_slug = ctx.book, ctx.lang, ctx.slug
    if path:
        if not path.endswith(".md"):
            raise DocError(f"link relativo non ammesso: {href}")
        if SCHEME.match(path) or ctx.source_file is None:
            raise DocError(f"link non risolvibile: {href}")
        source = (ctx.source_file.parent / Path(*PurePosixPath(path).parts)).resolve()
        found = _book_for_source(ctx, source)
        if found is None:
            raise DocError(f"link a pagina o libro sconosciuto: {href}")
        target_book, target_lang, target_slug = found
    ctx.links.append((target_slug, frag))
    ctx.resolved_links.append((target_book.name, target_lang, target_slug, frag))
    if ctx.fragment:
        target = target_book.fragment_href(target_lang, target_slug, frag)
    elif not path and frag:
        target = f"#{frag}"
    elif target_book is ctx.book and target_lang == ctx.lang:
        target = f"{target_slug}.html" + (f"#{frag}" if frag else "")
    elif target_book.name == "guide":
        target = f"../{target_slug}.html" + (f"#{frag}" if frag else "")
    elif ctx.book.name == "guide" and target_book.name == "manuale":
        target = f"manuale/{target_slug}.html" + (f"#{frag}" if frag else "")
    else:
        target = f"{target_slug}.html" + (f"#{frag}" if frag else "")
    tok.attrSet("href", target)


def _fix_image(tok, ctx: _Ctx) -> None:
    src = tok.attrGet("src") or ""
    if SCHEME.match(src) or not src.startswith("assets/"):
        raise DocError(f"immagine non ammessa (solo assets/<file>): {src}")
    name = src[len("assets/"):]
    base = _image_assets(ctx.src, ctx.book, ctx.lang)
    source = base / name
    if not source.is_file():
        raise DocError(f"immagine mancante: {src}")
    ctx.images.add(name)
    if ctx.fragment:
        target = "/guide/assets/"
        if ctx.book.name == "manuale":
            target += "manuale/"
        tok.attrSet("src", f"{target}img/{name}")
    else:
        tok.attrSet("src", f"{ctx.book.image_prefix()}img/{name}")
    tok.attrSet("loading", "lazy")


def _assets(src: Path) -> Path:
    return src / "assets"


def _image_assets(src: Path, book: Book, lang: str) -> Path:
    return (
        _assets(book.page_dir(src, lang))
        if book.name == "manuale"
        else _assets(src)
    )


def _localized_exercise(exercise: dict, lang: str) -> dict:
    if lang == "it":
        return exercise
    translations = exercise.get("i18n")
    localized = translations.get(lang) if isinstance(translations, dict) else None
    if not isinstance(localized, dict):
        raise DocError(
            f"{EXERCISES}: manca la traduzione {lang} per {exercise.get('id', '?')}"
        )
    result = dict(exercise)
    for field in ("title", "summary", "prerequisites", "verify", "restore"):
        value = localized.get(field)
        if not isinstance(value, str if field in {"title", "summary"} else list):
            raise DocError(
                f"{EXERCISES}: traduzione {lang} incompleta per "
                f"{exercise.get('id', '?')}.{field}"
            )
        result[field] = value
    translated_steps = localized.get("steps")
    steps = exercise.get("steps") or []
    if not isinstance(translated_steps, list) or len(translated_steps) != len(steps):
        raise DocError(
            f"{EXERCISES}: numero passi {lang} non corrisponde per {exercise.get('id', '?')}"
        )
    result["steps"] = [
        {**step, "action": translated_steps[index]}
        for index, step in enumerate(steps)
    ]
    expected = localized.get("expected")
    if not isinstance(expected, dict) or not isinstance(expected.get("summary"), str) or not isinstance(
        expected.get("example"), str
    ):
        raise DocError(
            f"{EXERCISES}: risultato atteso {lang} incompleto per {exercise.get('id', '?')}"
        )
    result["expected"] = expected
    translated_errors = localized.get("common_errors")
    errors = exercise.get("common_errors") or []
    if not isinstance(translated_errors, list) or len(translated_errors) != len(errors):
        raise DocError(
            f"{EXERCISES}: errori comuni {lang} non corrispondono per {exercise.get('id', '?')}"
        )
    result["common_errors"] = translated_errors
    return result


def _manual_source(text: str, book: Book, slug: str, lang: str) -> str:
    if book.name != "manuale" or slug != "playground":
        return text
    if PLAYGROUND_MARKER not in text:
        raise DocError(f"{book.name}/playground.md: manca {PLAYGROUND_MARKER}")
    try:
        catalog = json.loads(EXERCISES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise DocError(f"{EXERCISES}: catalogo esercizi non leggibile: {e}") from None
    exercises = catalog.get("exercises") if isinstance(catalog, dict) else None
    if not isinstance(exercises, list) or not exercises:
        raise DocError(f"{EXERCISES}: esercizi mancanti")
    rendered = []
    labels = (
        {
            "scenarios": "Scenari",
            "use_cases": "Casi d'uso",
            "requirements": "Requisiti",
            "prerequisites": "Prerequisiti",
            "steps": "Passi",
            "expected": "Risultato atteso",
            "verify": "Verifica e ripristino",
            "restore": "Ripristino",
            "errors": "Errori comuni",
            "dashboard_path": "Percorso dashboard",
            "minutes": "Tempo stimato",
            "minute": "minuti",
        }
        if lang == "it"
        else {
            "scenarios": "Scenarios",
            "use_cases": "Use cases",
            "requirements": "Requirements",
            "prerequisites": "Prerequisites",
            "steps": "Steps",
            "expected": "Expected result",
            "verify": "Verify and restore",
            "restore": "Restore",
            "errors": "Common errors",
            "dashboard_path": "Dashboard path",
            "minutes": "Estimated time",
            "minute": "minutes",
        }
    )
    for raw_exercise in exercises:
        if not isinstance(raw_exercise, dict):
            raise DocError(f"{EXERCISES}: esercizio non valido")
        exercise = _localized_exercise(raw_exercise, lang)
        ident = str(exercise.get("id", ""))
        title = str(exercise.get("title", ""))
        if not re.fullmatch(r"PG-\d{2}", ident) or not title:
            raise DocError(f"{EXERCISES}: ID o titolo esercizio non valido")
        anchor = ident.lower()
        lines = [
            f"## {ident} — {title} {{#{anchor}}}",
            "",
            str(exercise.get("summary", "")),
            "",
            f"**{labels['scenarios']}:**",
        ]
        scenarios = exercise.get("scenarios") or []
        if scenarios:
            lines[-1] = f"**{labels['scenarios']}:** " + ", ".join(
                f"[{item['id']} ({item['type']})](scenari.md#{item['id'].lower()})"
                for item in scenarios
            )
        use_cases = exercise.get("use_cases") or []
        lines.extend(
            [
                "",
                f"**{labels['use_cases']}:** "
                + ", ".join(
                    f"[{item}](scenari.md#{item.lower()})" for item in use_cases
                ),
                "",
                f"**{labels['requirements']}:** "
                + ", ".join(
                    str(item) for item in exercise.get("requirements", [])
                ),
                "",
                f"**{labels['prerequisites']}**",
            ]
        )
        lines.extend(f"- {item}" for item in exercise.get("prerequisites", []))
        lines.extend(["", f"### {labels['steps']} {ident} {{#{anchor}-passi}}", ""])
        for index, step in enumerate(exercise.get("steps", []), start=1):
            lines.append(f"{index}. {step.get('action', '')}")
            commands = step.get("commands") or {}
            for language, command in (
                ("PowerShell", commands.get("powershell")),
                ("bash", commands.get("bash")),
            ):
                if command:
                    lines.extend(
                        [
                            "",
                            f"**{language}**",
                            "",
                            f"```{'powershell' if language == 'PowerShell' else 'bash'}",
                            str(command),
                            "```",
                        ]
                    )
            if step.get("copilot"):
                lines.extend(["", "```text", str(step["copilot"]), "```"])
            if step.get("dashboard_path"):
                lines.extend(
                    ["", f"{labels['dashboard_path']}: `{step['dashboard_path']}`."]
                )
        expected = exercise.get("expected") or {}
        lines.extend(
            [
                "",
                f"### {labels['expected']} {ident} {{#{anchor}-atteso}}",
                "",
                str(expected.get("summary", "")),
                "",
                "```text",
                str(expected.get("example", "")),
                "```",
                "",
                f"### {labels['verify']} {ident} {{#{anchor}-verifica}}",
                "",
            ]
        )
        lines.extend(f"- {item}" for item in exercise.get("verify", []))
        lines.extend(["", f"**{labels['restore']}**"])
        lines.extend(f"- {item}" for item in exercise.get("restore", []))
        lines.extend(["", f"**{labels['errors']}**"])
        for error in exercise.get("common_errors", []):
            lines.append(
                f"- **{error.get('symptom', '')}** — {error.get('remedy', '')}"
            )
        lines.extend(
            [
                "",
                f"{labels['minutes']}: **{exercise.get('estimated_minutes')} {labels['minute']}**.",
                "",
            ]
        )
        rendered.append("\n".join(lines))
    return text.replace(PLAYGROUND_MARKER, "\n\n".join(rendered))


def render_page(
    src: Path,
    lang: str,
    slug: str,
    *,
    book: Book = GUIDE_BOOK,
    fragment: bool = False,
    books: tuple[Book, ...] = (GUIDE_BOOK, MANUAL_BOOK),
) -> Page:
    path = book.page_dir(Path(src), lang) / f"{slug}.md"
    if not path.is_file():
        raise DocError(f"{lang}/{slug}.md: pagina mancante")
    ctx = _Ctx(
        lang=lang,
        slug=slug,
        src=Path(src),
        book=book,
        fragment=fragment,
        source_file=path,
        books=books,
    )
    md = _md()
    parts = []
    try:
        source = _manual_source(
            path.read_text(encoding="utf-8"),
            book,
            slug,
            lang,
        )
        for block in _split_blocks(source):
            if block[0] == "md":
                parts.append(_render_md(md, block[1], ctx, allow_headings=True))
            elif block[0] == "box":
                kind = block[1]
                inner = _render_md(md, block[2], ctx, allow_headings=False)
                title = html.escape(UI[lang][kind])
                parts.append(f'<aside class="box box-{kind}"><p class="box-title">{title}</p>\n{inner}</aside>\n')
            else:
                labels = [label for label, _ in block[1]]
                buttons = "".join(
                    f'<button type="button" role="tab" data-tab="{html.escape(label)}"{SELECTED if n == 0 else ""}>{html.escape(label)}</button>'
                    for n, label in enumerate(labels)
                )
                panels = "".join(
                    f'<div class="tab-panel" role="tabpanel" data-tab="{html.escape(label)}"{"" if n == 0 else " hidden"}>'
                    f"{_render_md(md, body, ctx, allow_headings=False)}</div>"
                    for n, (label, body) in enumerate(block[1])
                )
                parts.append(f'<div class="tabs"><div class="tab-list" role="tablist">{buttons}</div>{panels}</div>\n')
    except DocError as exc:
        raise DocError(f"{lang}/{slug}.md: {exc}") from None
    if not ctx.title:
        raise DocError(f"{lang}/{slug}.md: manca il titolo (# Titolo)")
    sections = [
        {"a": s["a"], "s": s["s"], "x": re.sub(r"\s+", " ", " ".join(s["x"])).strip()} for s in ctx.sections
    ]
    return Page(
        slug,
        ctx.title,
        "".join(parts),
        ctx.toc,
        sections,
        ctx.anchors,
        ctx.links,
        ctx.resolved_links,
    )


def _template() -> str:
    return (TOOLS / "docs_template.html").read_text(encoding="utf-8")


def _fill(template: str, values: dict[str, str]) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def _book_ui(lang: str, book: Book) -> dict[str, str]:
    labels = dict(UI[lang])
    if book.name == "manuale":
        if lang == "it":
            labels.update(
                search="Cerca nel manuale",
                no_results="Nessun risultato",
                contents="Manuale",
                home="Manuale",
            )
        else:
            labels.update(search="Search the manual", contents="Manual", home="Manual")
    return labels


def _page_html(
    template: str,
    lang: str,
    pages: list[Page],
    idx: int,
    book: Book = GUIDE_BOOK,
    prelude: str = "",
) -> str:
    page, ui = pages[idx], _book_ui(lang, book)
    other = "en" if lang == "it" else "it"
    language_switch = ""
    if other in book.langs:
        href = (
            f"../../{other}/manuale/{page.slug}.html"
            if book.name == "manuale"
            else f"../{other}/{page.slug}.html"
        )
        language_switch = (
            f'<a class="pill lang" id="lang-switch" href="{href}" '
            f'title="{html.escape(ui["lang"])}">{other.upper()}</a>'
        )
    nav = "".join(
        f'<li><a href="{p.slug}.html"{CURRENT if p is page else ""}>{html.escape(p.title)}</a></li>' for p in pages
    )
    toc = "".join(
        f'<li class="l{lvl}"><a href="#{a}">{html.escape(t)}</a></li>' for lvl, a, t in page.toc
    )
    prev_link = (
        f'<a class="prev" rel="prev" href="{pages[idx - 1].slug}.html"><small>{html.escape(ui["prev"])}</small>{html.escape(pages[idx - 1].title)}</a>'
        if idx else "<span></span>"
    )
    next_link = (
        f'<a class="next" rel="next" href="{pages[idx + 1].slug}.html"><small>{html.escape(ui["next"])}</small>{html.escape(pages[idx + 1].title)}</a>'
        if idx + 1 < len(pages) else "<span></span>"
    )
    return _fill(template, {
        "lang": lang, "title": html.escape(page.title), "home": html.escape(ui["home"]), "slug": page.slug,
        "nav": nav, "toc": toc, "toc_label": html.escape(ui["toc"]), "contents": html.escape(ui["contents"]),
        "body": prelude + page.html, "prev": prev_link, "next": next_link, "search": html.escape(ui["search"]),
        "no_results": html.escape(ui["no_results"]), "dashboard": html.escape(ui["dashboard"]),
        "print": html.escape(ui["print"]), "other": other, "language_switch": language_switch,
        "asset_prefix": book.asset_prefix(), "home_href": f"{book.home_slug}.html",
    })


class _FragmentGuard(HTMLParser):
    """Reject active HTML and non-SPA URLs in generated fragments."""

    _blocked_tags = frozenset({"script", "style", "iframe", "object", "embed", "foreignobject"})
    _url_attrs = frozenset({"href", "src", "xlink:href", "action", "formaction"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._check(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._check(tag, attrs)

    def _check(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self._blocked_tags:
            self.problems.append(f"tag {tag} non ammesso")
        for name, value in attrs:
            low = name.lower()
            value = value or ""
            if low.startswith("on"):
                self.problems.append(f"attributo {name} non ammesso")
            if low == "style":
                self.problems.append("attributo style non ammesso")
            if low == "srcset":
                self.problems.append("attributo srcset non ammesso")
            if low in self._url_attrs and value:
                if not (
                    value.startswith(("#", "/guide/assets/", "http://", "https://", "mailto:"))
                ):
                    self.problems.append(f"URL non ammessa: {value}")


def _fragment(page: Page, prelude: str = "") -> str:
    body = prelude + page.html
    guard = _FragmentGuard()
    guard.feed(body)
    guard.close()
    if guard.problems:
        raise DocError(f"{page.slug}: HTML fragment non ammesso: {guard.problems[0]}")
    payload = {
        "title": page.title,
        "toc": [
            {"level": level, "anchor": anchor, "title": title}
            for level, anchor, title in page.toc
        ],
        "html": body,
        "anchors": sorted(page.anchors),
    }
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"


def _rendered_pages(
    src: Path,
    book: Book,
    *,
    fragment: bool = False,
) -> dict[str, list[Page]]:
    pages = book.pages
    known = (book,) + tuple(other for other in BOOKS.values() if other.name != book.name)
    return {
        lang: [
            render_page(
                src,
                lang,
                slug,
                book=book,
                fragment=fragment,
                books=known,
            )
            for slug in pages
        ]
        for lang in book.langs
    }


def _validate_links(src: Path, rendered: dict[str, list[Page]], book: Book) -> None:
    cache: dict[tuple[str, str, str], Page] = {
        (book.name, lang, page.slug): page
        for lang, pages in rendered.items()
        for page in pages
    }
    for pages in rendered.values():
        for page in pages:
            for target_name, target_lang, target_slug, anchor in page.resolved_links:
                key = (target_name, target_lang, target_slug)
                target = cache.get(key)
                if target is None:
                    target_book = BOOKS.get(target_name)
                    if target_book is None or target_slug not in target_book.pages:
                        raise DocError(
                            f"{book.name}/{page.slug}: link a pagina sconosciuta "
                            f"{target_name}/{target_lang}/{target_slug}"
                        )
                    target = render_page(
                        src,
                        target_lang,
                        target_slug,
                        book=target_book,
                        fragment=False,
                    )
                    cache[key] = target
                if anchor and anchor not in target.anchors:
                    raise DocError(
                        f"{book.name}/{page.slug}: ancora mancante "
                        f"{target_name}/{target_lang}/{target_slug}#{anchor}"
                    )


def _search_index(pages: list[Page]) -> str:
    entries = [
        {"p": page.slug, "t": page.title, "a": section["a"], "s": section["s"], "x": section["x"]}
        for page in pages
        for section in page.sections
    ]
    return json.dumps(entries, ensure_ascii=False, separators=(",", ":")) + "\n"


def _manual_prelude(book: Book, src: Path, lang: str) -> str:
    if book != MANUAL_BOOK:
        return ""
    meta_path = book.page_dir(Path(src), "it") / "meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        plugin = json.loads(
            (ROOT / "plugins" / "limet2-copilot" / "plugin.json").read_text(
                encoding="utf-8"
            )
        )
    except (OSError, json.JSONDecodeError) as e:
        raise DocError(f"{meta_path}: metadati manuale non leggibili: {e}") from None
    cli = meta.get("copilot_cli_version")
    checked_at = meta.get("collated_at")
    plugin_version = plugin.get("version")
    if not all(isinstance(value, str) and value for value in (cli, checked_at, plugin_version)):
        raise DocError(f"{meta_path}: copilot_cli_version, collated_at e plugin version richiesti")
    title = "Versioni collaudate" if lang == "it" else "Tested versions"
    return (
        f'<aside class="box box-note"><p class="box-title">{title}</p>'
        f"<p>Plugin {html.escape(plugin_version)} · GitHub Copilot CLI {html.escape(cli)} · "
        f"{html.escape(checked_at)}</p></aside>\n"
    )


def build_book(book: Book, src: Path = SRC) -> dict[str, str | bytes]:
    """Build one book without touching another book's output ownership."""
    static = _rendered_pages(src, book)
    fragments = _rendered_pages(src, book, fragment=True)
    _validate_links(src, static, book)
    template = _template()
    files: dict[str, str | bytes] = {}
    for lang, plist in static.items():
        prelude = _manual_prelude(book, src, lang)
        for idx, page in enumerate(plist):
            static_dir = book.static_dir(lang)
            files[f"{static_dir}/{page.slug}.html"] = _page_html(
                template, lang, plist, idx, book, prelude
            )
        data = _search_index(plist)
        files[f"{book.static_dir(lang)}/search-index.json"] = data
        files[f"{book.static_dir(lang)}/search-index.js"] = f"window.LIMET_INDEX={data.strip()};\n"
        for page in fragments[lang]:
            files[f"{book.fragment_dir(lang)}/{page.slug}.json"] = _fragment(
                page, prelude
            )
    if book.name == "guide":
        files["assets/docs.css"] = (TOOLS / "docs.css").read_text(encoding="utf-8")
        files["assets/docs.js"] = (TOOLS / "docs.js").read_text(encoding="utf-8")
    for lang in book.langs:
        assets = _image_assets(src, book, lang)
        if assets.is_dir():
            for f in sorted(assets.rglob("*")):
                if f.is_file():
                    relative = f.relative_to(assets).as_posix()
                    files[f"{book.asset_dir()}/{relative}"] = f.read_bytes()
    return files


def build(src: Path = SRC, langs=LANGS, pages=PAGES) -> dict[str, str | bytes]:
    """Backward-compatible guide build used by the existing guide unit tests."""
    custom = Book("guide", tuple(langs), tuple(pages), "panoramica")
    return build_book(custom, src)


def build_books(
    selection: str = "all",
    src: Path = SRC,
) -> tuple[dict[str, str | bytes], tuple[Book, ...]]:
    selected = tuple(BOOKS.values()) if selection == "all" else (BOOKS[selection],)
    files: dict[str, str | bytes] = {}
    for book in selected:
        for relative, content in build_book(book, src).items():
            if relative in files:
                raise DocError(f"due libri scrivono lo stesso file: {relative}")
            files[relative] = content
    return files, selected


def _read(path: Path) -> str | bytes:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw


def _book_owns(relative: str, book: Book) -> bool:
    parts = PurePosixPath(relative).parts
    if book.name == "guide":
        if len(parts) == 2 and parts[0] in book.langs:
            return True
        return (
            relative.startswith(f"fragments/{book.name}/")
            or relative in {"assets/docs.css", "assets/docs.js"}
            or relative.startswith("assets/img/")
        )
    return (
        any(relative.startswith(f"{lang}/manuale/") for lang in book.langs)
        or relative.startswith(f"fragments/{book.name}/")
        or relative.startswith("assets/manuale/")
    )


def diff(
    files: dict[str, str | bytes],
    out: Path = OUT,
    books: tuple[Book, ...] | None = None,
) -> list[str]:
    problems = []
    for rel, content in files.items():
        target = out / rel
        if not target.is_file():
            problems.append(f"mancante: {rel}")
        elif _read(target) != content:
            problems.append(f"diverso: {rel}")
    if out.is_dir():
        known = set(files)
        for f in sorted(out.rglob("*")):
            rel = f.relative_to(out).as_posix()
            owned = books is None or any(_book_owns(rel, book) for book in books)
            if f.is_file() and owned and rel not in known:
                problems.append(f"in più: {rel}")
    return problems


def _remove_book(out: Path, book: Book) -> None:
    if book.name == "guide":
        for lang in book.langs:
            folder = out / lang
            if folder.is_dir():
                for child in folder.iterdir():
                    if child.is_file():
                        child.unlink()
        for relative in ("assets/docs.css", "assets/docs.js"):
            (out / relative).unlink(missing_ok=True)
        shutil.rmtree(out / "assets" / "img", ignore_errors=True)
        shutil.rmtree(out / "fragments" / "guide", ignore_errors=True)
        return
    for lang in book.langs:
        shutil.rmtree(out / lang / "manuale", ignore_errors=True)
    shutil.rmtree(out / "fragments" / "manuale", ignore_errors=True)
    shutil.rmtree(out / "assets" / "manuale", ignore_errors=True)


def write(
    files: dict[str, str | bytes],
    out: Path = OUT,
    books: tuple[Book, ...] | None = None,
) -> None:
    if books is None and out.exists():
        shutil.rmtree(out)
    elif books is not None:
        for book in books:
            _remove_book(out, book)
    for rel, content in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--book",
        choices=("guide", "manuale", "all"),
        default="all",
        help="build only guide or manuale, or both",
    )
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed output is stale")
    args = ap.parse_args(argv)
    try:
        files, selected = build_books(args.book)
    except DocError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    scope = None if args.book == "all" else selected
    if args.check:
        problems = diff(files, books=scope)
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    write(files, books=scope)
    print(f"{len(files)} files in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
