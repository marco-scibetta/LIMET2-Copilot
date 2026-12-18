export interface Progress { fatti: number; totale: number }

export interface Doc { nome: string; presente: boolean; atteso: boolean }

export interface Cycle {
  id: string;
  stato: "attivo" | "archiviato";
  documenti: Doc[];
  mancanti: string[];
  avanzamento: Progress | null;
}

export function percent(p: Progress | null): number | null {
  if (!p || p.totale <= 0) return null;
  return Math.round((p.fatti / p.totale) * 100);
}

export function progressLabel(p: Progress | null): string {
  return p ? `${p.fatti}/${p.totale}` : "—";
}

/** Active cycles first, then archived ones; each group by id. */
export function orderCycles(cycles: Cycle[]): Cycle[] {
  const rank = (c: Cycle) => (c.stato === "attivo" ? 0 : 1);
  return [...cycles].sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id));
}

export type CycleScope = "all" | "attivo" | "archiviato";

/** Cycles of the chosen state whose id or document names contain every word typed. */
export function filterCycles(cycles: Cycle[], scope: CycleScope, text: string): Cycle[] {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  return cycles.filter((c) => {
    if (scope !== "all" && c.stato !== scope) return false;
    const hay = [c.id, ...c.documenti.map((d) => d.nome)].join(" ").toLowerCase();
    return words.every((w) => hay.includes(w));
  });
}

export function missingDocs(c: Cycle): string[] {
  return c.documenti.filter((d) => d.atteso && !d.presente).map((d) => d.nome);
}

export interface Session { resumeId: string; name?: string | null; modifiedAt?: string | null; cwd?: string | null; branch?: string | null }
export interface SessionsAnswer { disponibile: boolean; sessioni: Session[] }

/** The sessions block is hidden whenever Copilot answered nothing usable. */
export function sessionsVisible(a: SessionsAnswer | null): boolean {
  return !!a && a.disponibile && a.sessioni.length > 0;
}

export function resumeCommand(root: string, resumeId: string, shell: "powershell" | "bash"): string {
  const q = shell === "bash" ? `'${root.replace(/'/g, `'\\''`)}'` : `"${root.replace(/[`$"]/g, (c) => "`" + c)}"`;
  const id = shell === "bash" ? `'${resumeId.replace(/'/g, `'\\''`)}'` : `"${resumeId.replace(/[`$"]/g, (c) => "`" + c)}"`;
  return `copilot -C ${q} --resume ${id}`;
}

export interface DoctorCheck { id: string; title: string; status: "ok" | "warn" | "error" | "info"; cause: string; remedy: string; command: string }
export interface DoctorReport { checks: DoctorCheck[]; summary: Record<string, number> }

export type Level = "ok" | "warn" | "error" | "info";

export interface Indicator { key: string; label: string; level: Level; cause: string }

const GROUPS: [string, string[]][] = [
  ["env", ["uv", "venv"]],
  ["qdrant", ["qdrant"]],
  ["ollama", ["ollama"]],
  ["db", ["db"]],
  ["graphify", ["graphify"]],
];
const SEVERITY: Record<Level, number> = { error: 3, warn: 2, info: 1, ok: 0 };

/** One indicator per system area, showing the worst level among its checks. */
export function indicators(report: DoctorReport | null): Indicator[] {
  if (!report) return [];
  return GROUPS.flatMap(([key, ids]) => {
    const found = report.checks.filter((c) => ids.includes(c.id));
    if (!found.length) return [];
    const worst = found.reduce((a, b) => (SEVERITY[b.status] > SEVERITY[a.status] ? b : a));
    return [{ key, label: worst.title, level: worst.status, cause: worst.cause }];
  });
}

export function problemCount(report: DoctorReport | null): number {
  return report ? report.checks.filter((c) => c.status === "warn" || c.status === "error").length : 0;
}

/** Integration cards: problems first, then warnings, unknown, healthy; ties keep their order. */
export function bySeverity<T extends { level?: string }>(items: T[]): T[] {
  const rank = (l?: string) => (l === "error" ? 3 : l === "warn" ? 2 : l === "ok" ? 0 : 1);
  return items.map((item, order) => ({ item, order })).sort((a, b) => rank(b.item.level) - rank(a.item.level) || a.order - b.order).map((x) => x.item);
}
