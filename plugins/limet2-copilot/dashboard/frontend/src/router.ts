export interface Route {
  path: string[];
  params: Record<string, string>;
}

export const PAGES = ["home", "nuovo", "cerca", "artefatti", "integrazioni", "altro", "documentazione", "manuale", "playground", "impostazioni"] as const;
export const NAV_PAGES = PAGES.filter((page) => page !== "impostazioni");
export type Page = (typeof PAGES)[number];

/** Parses `#/impostazioni/repository?progetto=my-app` into path segments and query parameters. */
export function parseHash(hash: string): Route {
  const raw = hash.replace(/^#\/?/, "");
  const [pathPart, queryPart = ""] = raw.split("?", 2);
  const path = pathPart.split("/").filter(Boolean).map(decodeURIComponent);
  const params: Record<string, string> = {};
  for (const pair of queryPart.split("&")) {
    if (!pair) continue;
    const [key, value = ""] = pair.split("=", 2);
    params[decodeURIComponent(key)] = decodeURIComponent(value);
  }
  return { path, params };
}

export function buildHash(path: string[], params: Record<string, string> = {}): string {
  const query = Object.entries(params)
    .filter(([, v]) => v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
    .join("&");
  const base = "#/" + path.map(encodeURIComponent).join("/");
  return query ? `${base}?${query}` : base;
}

export function pageHash(page: Page, project = "", language: "it" | "en" = "it"): string {
  const params: Record<string, string> = project ? { progetto: project } : {};
  if (page === "home") return buildHash([], params);
  const path = page === "manuale" ? ["manuale", "index"] : [page];
  return buildHash(path, page === "manuale" ? { ...params, lingua: language } : params);
}

export function projectHash(route: Route, project: string): string {
  return buildHash(route.path, { ...route.params, progetto: project });
}

export function languageHash(route: Route, language: "it" | "en"): string {
  const guide = route.path[0] === "documentazione" && route.path[1] === "guide";
  const manual = route.path[0] === "manuale";
  if (!guide && !manual) {
    return buildHash(route.path, route.params);
  }
  return buildHash(route.path, { ...route.params, lingua: language });
}

export function pageOf(route: Route): Page {
  const first = route.path[0];
  return (PAGES as readonly string[]).includes(first) ? (first as Page) : "home";
}

export interface Shortcut {
  ctrl: boolean;
  key: string;
}

/** Ctrl+K search, Ctrl+N new, Ctrl+, settings. */
export function shortcutTarget(e: Shortcut): string[] | null {
  if (!e.ctrl) return null;
  if (e.key === "n") return ["nuovo"];
  if (e.key === ",") return ["impostazioni", "generale"];
  return null;
}
