import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { checkAnchor, DOC_PAGES, docsHref, docsRoute, manualRoute, settingAnchor, viewHelp } from "./docs";
import { NAV_PAGES, PAGES } from "./router";
import { DICTIONARIES, translate } from "./i18n";
import { DocumentationLanding } from "./views/Docs";

const HTML = import.meta.glob("../../../docs/html/*/*.html", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const htmlOf = (lang: string, page: string): string | undefined => HTML[`../../../docs/html/${lang}/${page}.html`];
const anchors = (lang: string, page: string): Set<string> => {
  const html = htmlOf(lang, page);
  if (html === undefined) throw new Error(`guide page missing: ${lang}/${page}`);
  return new Set([...html.matchAll(/id="([^"]+)"/g)].map((m) => m[1]));
};
const target = (href: string): [string, string, string] => {
  const m = /^\/guide\/(\w+)\/([\w-]+)\.html(?:#(.+))?$/.exec(href);
  if (!m) throw new Error(href);
  return [m[1], m[2], m[3] ?? ""];
};
const spaTarget = (href: string): [string, string, string] => {
  const [path, query = ""] = href.split("?");
  const match = /^#\/documentazione\/guide\/([\w-]+)$/.exec(path);
  if (!match) throw new Error(href);
  const params = new URLSearchParams(query);
  return [params.get("lingua") ?? "", match[1], params.get("ancora") ?? ""];
};

describe("guide links", () => {
  it("u940 builds the guide URL with language, page and optional anchor", () => {
    expect(docsHref("it", "faq")).toBe("/guide/it/faq.html");
    expect(docsHref("en", "dashboard", "home")).toBe("/guide/en/dashboard.html#home");
    expect(docsRoute("it", "faq")).toBe("#/documentazione/guide/faq?lingua=it");
    expect(docsRoute("en", "dashboard", "home")).toBe("#/documentazione/guide/dashboard?lingua=en&ancora=home");
    expect(manualRoute("index")).toBe("#/manuale/index?lingua=it");
    expect(manualRoute("playground", "pg-03")).toBe("#/manuale/playground?lingua=it&ancora=pg-03");
    expect(manualRoute("index", "", "en")).toBe("#/manuale/index?lingua=en");
  });

  it("u941 turns a configuration key into its guide anchor", () => {
    expect(settingAnchor("infra.qdrant.port")).toBe("infra-qdrant-port");
    expect(settingAnchor("general.dashboard.open_browser")).toBe("general-dashboard-open-browser");
    expect(settingAnchor("db.timeout_seconds")).toBe("db-timeout-seconds");
  });

  it("u942 lists the same pages the guide has, in both languages", () => {
    for (const lang of ["it", "en"]) for (const p of DOC_PAGES) expect(htmlOf(lang, p) !== undefined, `${lang}/${p}`).toBe(true);
  });

  it("u943 the contextual help of every view lands on an existing anchor", () => {
    for (const lang of ["it", "en"] as const) {
      for (const page of PAGES) {
        const [l, p, a] = spaTarget(viewHelp(lang, page));
        expect(anchors(l, p).has(a), `${lang} ${page} -> ${p}#${a}`).toBe(true);
      }
      for (const tab of ["generale", "infrastruttura", "hook", "database", "repository", "configurazione"]) {
        const [l, p, a] = spaTarget(viewHelp(lang, "impostazioni", tab));
        expect(anchors(l, p).has(a), `${lang} ${tab}`).toBe(true);
      }
    }
  });

  it("u944 every doctor check lands on an existing troubleshooting anchor", () => {
    const ids = ["data-dir", "home", "venv", "config", "project", "vcs", "search", "instructions", "foreign-graphify", "foreign-qdrant", "db", "foreign", "foreign-dotenv", "coexistence", "ollama", "uv"];
    for (const lang of ["it", "en"]) for (const id of ids) expect(anchors(lang, "risoluzione-problemi").has(checkAnchor(id)), id).toBe(true);
    expect(checkAnchor("ollama")).toBe("diagnostica");
    expect(checkAnchor("data-dir")).toBe("check-data-folder");
    expect(checkAnchor("coexistence")).toBe("check-coexistence");
  });

  it("u945 the dictionaries have a title for every guide page and no leftover placeholder", () => {
    for (const dict of Object.values(DICTIONARIES) as Record<string, string>[]) {
      for (const p of DOC_PAGES) expect(dict[`doc.page.${p}`], p).toBeTruthy();
      expect(dict["nav.playground"]).toBeTruthy();
      expect(dict["doc.manual"]).toBeTruthy();
      expect(dict["doc.missing"]).toBeUndefined();
    }
  });

  it("u987 Manuale has primary navigation and a rendered Documentation entry in both UI languages", () => {
    expect(NAV_PAGES).toContain("manuale");
    for (const lang of ["it", "en"] as const) {
      const html = renderToStaticMarkup(createElement(DocumentationLanding, {
        lang,
        t: (key) => translate(lang, key),
      }));
      const text = html.replaceAll("&#x27;", "'");
      expect(html).toContain(`href="#/manuale/index?lingua=${lang}"`);
      expect(text).toContain(translate(lang, "doc.manual"));
      expect(text).toContain(translate(lang, "nav.manuale"));
    }
  });
});
