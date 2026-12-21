import { useEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import { useApp } from "../context";
import { DOC_PAGES, docsRoute, manualRoute, type DocPage } from "../docs";
import type { Key, Lang } from "../i18n";

export interface DocToc {
  level: number;
  anchor: string;
  title: string;
}

export interface DocFragment {
  title: string;
  toc: DocToc[];
  html: string;
  anchors: string[];
}

interface SearchEntry {
  p: string;
  t: string;
  a: string;
  s: string;
  x: string;
}

/** The "?" next to a setting or a check stays inside the documentation SPA. */
export function HelpLink({ page, anchor }: { page: DocPage; anchor: string }) {
  const { t, lang } = useApp();
  return <a className="help" href={docsRoute(lang, page, anchor)} title={t("doc.help")} aria-label={t("doc.help")}>?</a>;
}

function DocReader({ book, lang, page }: { book: "guide" | "manuale"; lang: Lang; page: string }) {
  const { client, t, alert, navigate, route } = useApp();
  const [fragment, setFragment] = useState<DocFragment | null>(null);
  const [search, setSearch] = useState("");
  const [index, setIndex] = useState<SearchEntry[]>([]);
  const body = useRef<HTMLDivElement>(null);
  const anchor = route.params.ancora ?? "";
  const path = book === "manuale"
    ? `/api/docs/manuale/${lang}/${encodeURIComponent(page)}`
    : `/api/docs/guide/${lang}/${encodeURIComponent(page)}`;
  const searchPath = `/api/docs/${book}/${lang}/search`;

  useEffect(() => {
    let live = true;
    setFragment(null);
    client.get<DocFragment>(path).then((value) => {
      if (!live) return;
      setFragment(value);
      if (anchor) window.setTimeout(() => document.getElementById(anchor)?.scrollIntoView(), 0);
    }, (error) => alert("error", (error as Error).message));
    return () => { live = false; };
  }, [client, path, anchor, alert]);

  useEffect(() => {
    client.get<SearchEntry[]>(searchPath).then(setIndex, () => setIndex([]));
  }, [client, searchPath]);

  const matches = useMemo(() => {
    const folded = (text: string) => text.toLocaleLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const words = folded(search).split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    return index.filter((entry) => {
      const text = folded(`${entry.t} ${entry.s} ${entry.x}`);
      return words.every((word) => text.includes(word));
    }).slice(0, 20);
  }, [index, search]);

  const openSearchResult = (entry: SearchEntry) => {
    navigate(
      book === "manuale"
        ? ["manuale", entry.p]
        : ["documentazione", "guide", entry.p],
      { lingua: lang, ancora: entry.a },
    );
  };

  const copyCode = (event: MouseEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement;
    if (!target.closest(".copy")) return;
    const code = target.closest(".code")?.querySelector("code")?.textContent ?? "";
    navigator.clipboard.writeText(code).then(
      () => alert("info", t("copied")),
      () => alert("warning", code),
    );
  };

  if (!fragment) return <div className="card"><p className="muted">{t("doc.loading")}</p></div>;
  return (
    <div className="doc-reader">
      <nav className="doc-crumbs">
        <a href="#/documentazione">{t("nav.documentazione")}</a>
        <span>›</span>
        <strong>{fragment.title}</strong>
        {book === "guide" && (
          <span className="quick">
            <button type="button" disabled={lang === "it"} onClick={() => navigate(["documentazione", "guide", page], { lingua: "it", ancora: anchor })}>IT</button>
            <button type="button" disabled={lang === "en"} onClick={() => navigate(["documentazione", "guide", page], { lingua: "en", ancora: anchor })}>EN</button>
          </span>
        )}
      </nav>
      <section className="doc-toolbar">
        <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder={t("doc.search")} aria-label={t("doc.search")} />
        <button type="button" onClick={() => window.print()}>{t("doc.print")}</button>
      </section>
      {search && (
        <section className="card doc-search-results" aria-live="polite">
          <h3>{t("doc.search")}</h3>
          {matches.length === 0 ? <p className="muted">{t("doc.search.none")}</p> : (
            <ul>{matches.map((entry) => (
              <li key={`${entry.p}:${entry.a}`}>
                <button type="button" className="link-button" onClick={() => openSearchResult(entry)}>
                  <strong>{entry.s}</strong> <small>{entry.t}</small>
                </button>
              </li>
            ))}</ul>
          )}
        </section>
      )}
      <div className="doc-layout">
        <article className="card doc-body" ref={body} onClick={copyCode} dangerouslySetInnerHTML={{ __html: fragment.html }} />
        <aside className="card doc-toc">
          <h3>{t("doc.toc")}</h3>
          <ul>{fragment.toc.map((entry) => (
            <li key={`${entry.level}:${entry.anchor}`} className={`level-${entry.level}`}>
              <a href={book === "manuale"
                ? manualRoute(page, entry.anchor, lang)
                : docsRoute(lang, page as DocPage, entry.anchor)}>{entry.title}</a>
            </li>
          ))}</ul>
        </aside>
      </div>
    </div>
  );
}

export function GuideReader() {
  const { route, lang } = useApp();
  const page = route.path[2] || "panoramica";
  const guideLang = route.params.lingua === "en" ? "en" : route.params.lingua === "it" ? "it" : lang;
  return <DocReader book="guide" lang={guideLang} page={page} />;
}

export function ManualReader() {
  const { route, lang } = useApp();
  const manualLang = route.params.lingua === "en" ? "en" : route.params.lingua === "it" ? "it" : lang;
  return <DocReader book="manuale" lang={manualLang} page={route.path[1] || "index"} />;
}

export function DocumentationLanding({ lang, t }: { lang: Lang; t: (key: Key) => string }) {
  return (
    <div className="page-stack">
      <div className="card manual-entry">
        <div>
          <span className="eyebrow">LIMET2-Copilot</span>
          <h2>{t("doc.manual")}</h2>
          <p className="muted">{t("doc.manual.description")}</p>
        </div>
        <a className="button primary" href={manualRoute("index", "", lang)}>{t("nav.manuale")}</a>
      </div>
      <div className="card">
        <h2>{t("nav.documentazione")}</h2>
        <p className="muted">{t("doc.intro")}</p>
        <div className="quick">
          <a className="button" href="#/playground">{t("doc.playground")}</a>
        </div>
      </div>
      <div className="card">
        <h3>{t("nav.documentazione")}</h3>
        <ul className="doc-list">
          {DOC_PAGES.map((page) => (
            <li key={page}><a href={docsRoute(lang, page)}>{t(`doc.page.${page}` as "doc.page.faq")}</a></li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export default function Docs() {
  const { t, route, lang } = useApp();
  if (route.path[1] === "guide") return <GuideReader />;
  return <DocumentationLanding lang={lang} t={t} />;
}
