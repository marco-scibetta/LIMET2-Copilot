import type { Lang } from "./i18n";
import type { Page } from "./router";
import { buildHash } from "./router";

export const DOC_PAGES = [
  "panoramica", "installazione", "primo-avvio", "dashboard", "impostazioni", "project-init", "workflow",
  "riferimento-comandi", "repository-remoti", "vscode", "risoluzione-problemi", "faq", "note-di-rilascio",
] as const;
export type DocPage = (typeof DOC_PAGES)[number];

export function docsHref(lang: Lang, page: DocPage, anchor = ""): string {
  return `/guide/${lang}/${page}.html${anchor ? `#${anchor}` : ""}`;
}

export function docsRoute(lang: Lang, page: DocPage, anchor = ""): string {
  return buildHash(["documentazione", "guide", page], { lingua: lang, ancora: anchor });
}

export function manualRoute(page: string, anchor = "", lang: Lang = "it"): string {
  return buildHash(["manuale", page], { lingua: lang, ancora: anchor });
}

/** The guide anchor of a configuration key: dots and underscores become dashes (`infra.qdrant.port` is `infra-qdrant-port`). */
export const settingAnchor = (key: string): string => key.replace(/[._]/g, "-");

const CHECK_ANCHORS: Record<string, string> = {
  "data-dir": "check-data-folder", home: "check-data-folder", venv: "check-python-environment", config: "check-configuration",
  project: "check-project", vcs: "check-remote-repository", search: "check-cerebro-search", instructions: "check-agent-instructions",
  "foreign-graphify": "check-foreign-graphify", "foreign-qdrant": "check-foreign-qdrant", db: "check-database",
  foreign: "check-foreign-installations", coexistence: "check-coexistence", "foreign-dotenv": "check-file-env",
};

/** The troubleshooting entry of a doctor check; checks without their own entry lead to the diagnostics section. */
export const checkAnchor = (id: string): string => CHECK_ANCHORS[id] ?? "diagnostica";

const VIEW_GUIDE: Record<Page, [DocPage, string]> = {
  home: ["dashboard", "home"], nuovo: ["dashboard", "nuovo"], cerca: ["dashboard", "cerca"], artefatti: ["dashboard", "artefatti"],
  integrazioni: ["dashboard", "integrazioni"], altro: ["dashboard", "operazioni"], documentazione: ["dashboard", "documentazione"],
  manuale: ["dashboard", "documentazione"], playground: ["dashboard", "documentazione"],
  impostazioni: ["impostazioni", "generale"],
};

/** The guide entry of the current view; in Settings the tab picks the section. */
export function viewHelp(lang: Lang, page: Page, tab = ""): string {
  const [doc, anchor] = VIEW_GUIDE[page];
  return docsRoute(lang, doc, page === "impostazioni" && tab ? tab : anchor);
}
