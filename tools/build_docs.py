"""Build the HTML guides from ``docs-src/{it,en}/*.md`` (development tool, never shipped).

Markdown dialect on top of CommonMark (markdown-it-py):
  * ``## Title {#anchor}``  explicit, language-independent anchors (required on h2/h3);
  * ``::: note|tip|warning|danger`` ... ``:::``  call-out boxes;
  * ``::: tabs`` with ``=== Windows`` / ``=== macOS`` / ``=== Linux`` separators, ``:::`` to close;
  * ```` ```mermaid ```` blocks are replaced by the pre-rendered SVG in ``docs-src/_diagrams/<sha1[:12]>.svg``
    (made by ``tools/render_diagrams.py``); a missing SVG is a build error.

Usage: ``python tools/build_docs.py [--check]``. ``--check`` writes nothing and exits 1
when the committed output differs from what the sources produce (CI, TST-15).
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
from pathlib import Path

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


@dataclass
class Page:
    slug: str
    title: str
    html: str
    toc: list[tuple[int, str, str]]  # (level, anchor, text)
    sections: list[dict]
    anchors: set[str]
    links: list[tuple[str, str]]  # (page, anchor) internal targets, anchor may be ""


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
    title: str = ""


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


def _fix_link(tok, ctx: _Ctx) -> None:
    href = tok.attrGet("href") or ""
    if SCHEME.match(href):
        tok.attrSet("rel", "noopener")
        tok.attrSet("class", "external")
        return
    path, _, frag = href.partition("#")
    if path.endswith(".md"):
        page = path[:-3]
        ctx.links.append((page, frag))
        tok.attrSet("href", f"{page}.html" + (f"#{frag}" if frag else ""))
    elif not path and frag:
        ctx.links.append((ctx.slug, frag))


def _fix_image(tok, ctx: _Ctx) -> None:
    src = tok.attrGet("src") or ""
    if SCHEME.match(src) or not src.startswith("assets/"):
        raise DocError(f"immagine non ammessa (solo assets/<file>): {src}")
    name = src[len("assets/"):]
    if not (_assets(ctx.src) / name).is_file():
        raise DocError(f"immagine mancante: {src}")
    ctx.images.add(name)
    tok.attrSet("src", f"../assets/img/{name}")
    tok.attrSet("loading", "lazy")


def _assets(src: Path) -> Path:
    return src / "assets"


def render_page(src: Path, lang: str, slug: str) -> Page:
    path = src / lang / f"{slug}.md"
    if not path.is_file():
        raise DocError(f"{lang}/{slug}.md: pagina mancante")
    ctx = _Ctx(lang=lang, slug=slug, src=src)
    md = _md()
    parts = []
    try:
        for block in _split_blocks(path.read_text(encoding="utf-8")):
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
    return Page(slug, ctx.title, "".join(parts), ctx.toc, sections, ctx.anchors, ctx.links)


def _template() -> str:
    return (TOOLS / "docs_template.html").read_text(encoding="utf-8")


def _fill(template: str, values: dict[str, str]) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)


def _page_html(template: str, lang: str, pages: list[Page], idx: int) -> str:
    page, ui = pages[idx], UI[lang]
    other = "en" if lang == "it" else "it"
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
        "body": page.html, "prev": prev_link, "next": next_link, "search": html.escape(ui["search"]),
        "no_results": html.escape(ui["no_results"]), "dashboard": html.escape(ui["dashboard"]),
        "print": html.escape(ui["print"]), "other": other, "other_label": other.upper(), "lang_label": html.escape(ui["lang"]),
    })


def build(src: Path = SRC, langs=LANGS, pages=PAGES) -> dict[str, str | bytes]:
    """Return ``{relative output path: content}`` for every generated file (nothing is written)."""
    built: dict[str, list[Page]] = {lang: [render_page(src, lang, slug) for slug in pages] for lang in langs}
    template = _template()
    files: dict[str, str | bytes] = {}
    for lang, plist in built.items():
        for idx, page in enumerate(plist):
            files[f"{lang}/{page.slug}.html"] = _page_html(template, lang, plist, idx)
        entries = [
            {"p": p.slug, "t": p.title, "a": s["a"], "s": s["s"], "x": s["x"]} for p in plist for s in p.sections
        ]
        data = json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
        files[f"{lang}/search-index.json"] = data + "\n"
        files[f"{lang}/search-index.js"] = f"window.LIMET_INDEX={data};\n"
    files["assets/docs.css"] = (TOOLS / "docs.css").read_text(encoding="utf-8")
    files["assets/docs.js"] = (TOOLS / "docs.js").read_text(encoding="utf-8")
    assets = _assets(src)
    if assets.is_dir():
        for f in sorted(assets.iterdir()):
            if f.is_file():
                files[f"assets/img/{f.name}"] = f.read_bytes()
    return files


def _read(path: Path) -> str | bytes:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw


def diff(files: dict[str, str | bytes], out: Path = OUT) -> list[str]:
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
            if f.is_file() and rel not in known:
                problems.append(f"in più: {rel}")
    return problems


def write(files: dict[str, str | bytes], out: Path = OUT) -> None:
    if out.exists():
        shutil.rmtree(out)
    for rel, content in files.items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed output is stale")
    args = ap.parse_args(argv)
    try:
        files = build()
    except DocError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.check:
        problems = diff(files)
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    write(files)
    print(f"{len(files)} files in {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
