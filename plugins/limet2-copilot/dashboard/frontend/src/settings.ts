export type FieldType = "bool" | "int" | "str" | "list[str]";

export interface Field {
  chiave: string;
  tipo: FieldType;
  riavvio: boolean;
  segreto: boolean;
  valore?: unknown;
  predefinito?: unknown;
  origine?: "default" | "file" | "variabile";
  sola_lettura?: boolean;
  variabile?: string;
  impostato?: boolean;
  aggiornato_il?: string | null;
}

export const GLOBAL_SECTIONS = ["generale", "infrastruttura", "hook"] as const;
export const PROJECT_SECTIONS = ["database", "repository"] as const;
export const TABS = [...GLOBAL_SECTIONS, ...PROJECT_SECTIONS, "configurazione"] as const;
export type Tab = (typeof TABS)[number];

export const isProjectSection = (tab: string): boolean => (PROJECT_SECTIONS as readonly string[]).includes(tab);
export const hasTest = (tab: string): boolean => tab === "infrastruttura" || tab === "database" || tab === "repository";

export function tabOf(path: string[]): Tab {
  return (TABS as readonly string[]).includes(path[1]) ? (path[1] as Tab) : "generale";
}

export type Parsed = { ok: true; value: unknown } | { ok: false };

/** The editable text of a field: booleans stay booleans, lists become one entry per line. */
export function toDraft(type: FieldType, value: unknown): string | boolean {
  if (type === "bool") return value === true;
  if (type === "list[str]") return Array.isArray(value) ? value.join("\n") : "";
  return value === null || value === undefined ? "" : String(value);
}

export function parseDraft(type: FieldType, draft: string | boolean): Parsed {
  if (type === "bool") return typeof draft === "boolean" ? { ok: true, value: draft } : { ok: false };
  const text = String(draft);
  if (type === "int") return /^-?\d+$/.test(text.trim()) ? { ok: true, value: Number(text.trim()) } : { ok: false };
  if (type === "list[str]") return { ok: true, value: text.split(/\r?\n/).map((s) => s.trim()).filter(Boolean) };
  return { ok: true, value: text };
}

export interface ChangeSet { values: Record<string, unknown>; invalid: string[] }

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Only the fields whose draft differs from the stored value are sent; secrets and read-only fields never are. */
export function changeSet(fields: Field[], drafts: Record<string, string | boolean>): ChangeSet {
  const values: Record<string, unknown> = {};
  const invalid: string[] = [];
  for (const f of fields) {
    if (f.segreto || f.sola_lettura || !(f.chiave in drafts)) continue;
    const parsed = parseDraft(f.tipo, drafts[f.chiave]);
    if (!parsed.ok) { invalid.push(f.chiave); continue; }
    if (!same(parsed.value, f.valore)) values[f.chiave] = parsed.value;
  }
  return { values, invalid };
}

/** The key a project secret is stored under, e.g. ``db.password`` of ``my-app`` is ``db.my-app.password``. */
export function secretOwner(key: string, slug: string): string {
  const [area, name] = key.split(".");
  return `${area}.${slug}.${name}`;
}

/** Splits the server's "key: reason; key: reason" cause into a map, so each reason can sit next to its field. */
export function fieldProblems(cause: string, keys: string[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of cause.split("; ")) {
    const key = keys.find((k) => part.startsWith(`${k}: `));
    if (key) out[key] = part.slice(key.length + 2);
  }
  return out;
}

export interface Difference { chiave: string; prima: unknown; dopo: unknown }
export interface SaveAnswer { differenze: Difference[]; scritto: boolean; backup: string | null; riavvio: string[]; avvisi: string[] }

export function showValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) return value.length ? value.join(", ") : "[]";
  return String(value);
}

export function needsRestart(answer: SaveAnswer): boolean {
  return answer.riavvio.length > 0;
}

export const needsReindex = (answer: SaveAnswer): boolean => answer.avvisi.some((a) => a.includes("Re-index force"));

export function envOverrides(fields: Field[]): Field[] {
  return fields.filter((f) => f.origine === "variabile");
}

export interface Group { area: string; campi: Field[] }

/** Fields grouped by the area before the first dot of the key, in the order the server sent them. */
export function groupByArea(fields: Field[]): Group[] {
  const groups: Group[] = [];
  for (const f of fields) {
    const area = f.chiave.includes(".") ? f.chiave.split(".")[0] : "";
    const group = groups.find((g) => g.area === area);
    if (group) group.campi.push(f); else groups.push({ area, campi: [f] });
  }
  return groups;
}

/** Drafts that differ from the stored values, plus the ones that cannot be parsed yet. */
export const changeCount = (set: ChangeSet): number => Object.keys(set.values).length + set.invalid.length;

const LOGIN_ENV = ["GH_TOKEN", "GITHUB_TOKEN", "COPILOT_GITHUB_TOKEN"];

/** True for the variables Copilot CLI and gh use to sign in: the VCS token must not live there. */
export const isLoginEnv = (name: string): boolean => LOGIN_ENV.includes(name.trim().toUpperCase());

export interface DetectAnswer { origine: string; suggerimento: { provider?: string; api_url?: string; repo?: string }; salvato: boolean }

/** Drafts suggested by the git origin; only keys the form really has are returned. */
export function detectDrafts(answer: DetectAnswer, fields: Field[]): Record<string, string> {
  const known = new Set(fields.map((f) => f.chiave));
  const out: Record<string, string> = {};
  for (const [key, value] of [["vcs.provider", answer.suggerimento.provider], ["vcs.api_url", answer.suggerimento.api_url], ["vcs.repo", answer.suggerimento.repo]] as const) {
    if (value && known.has(key)) out[key] = value;
  }
  return out;
}