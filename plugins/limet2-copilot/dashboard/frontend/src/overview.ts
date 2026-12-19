import { indicators, orderCycles, type Cycle, type DoctorReport, type Level, progressLabel } from "./artifacts";
import { history, isActive, type Job } from "./ops";

export interface Tile {
  key: "chunks" | "reindex" | "qdrant" | "ollama" | "jobs" | "cycle";
  value: string;
  level: Level;
  href: string;
  /** Set when the value is a moment in time, so the view can render it in the user language. */
  ago?: Ago;
}

export interface Ago { unit: "now" | "min" | "h" | "d"; n: number }

export function ago(iso: string | null | undefined, now: number): Ago | null {
  const then = iso ? Date.parse(iso) : NaN;
  if (Number.isNaN(then)) return null;
  const minutes = Math.max(0, Math.floor((now - then) / 60000));
  if (minutes < 1) return { unit: "now", n: 0 };
  if (minutes < 60) return { unit: "min", n: minutes };
  if (minutes < 1440) return { unit: "h", n: Math.floor(minutes / 60) };
  return { unit: "d", n: Math.floor(minutes / 1440) };
}

/** Jobs of one project, most recent first; jobs without a project (setup, doctor) are kept. */
export function projectJobs(jobs: Job[], slug: string | undefined, limit = 5): Job[] {
  return history(jobs).filter((j) => !j.progetto || j.progetto === slug).slice(0, limit);
}

export function lastReindex(jobs: Job[], slug: string | undefined): Job | null {
  return history(jobs).find((j) => j.tipo === "reindex" && j.progetto === slug && j.stato === "ok") ?? null;
}

/** First expected document of the cycle that is still missing: what to write next. */
export function nextStep(cycle: Cycle | null | undefined): string | null {
  if (!cycle) return null;
  return cycle.documenti.find((d) => d.atteso && !d.presente)?.nome ?? null;
}

export function currentCycle(cycles: Cycle[]): Cycle | null {
  return orderCycles(cycles).find((c) => c.stato === "attivo") ?? null;
}

export interface TileInput {
  slug: string;
  chunks: number | null;
  report: DoctorReport | null;
  jobs: Job[] | null;
  cycles: Cycle[] | null;
  now: number;
}

/** The six status tiles; each one falls back to "—" on its own when its source is unknown. */
export function tiles(i: TileInput): Tile[] {
  const found = indicators(i.report);
  const level = (key: string): Level => found.find((x) => x.key === key)?.level ?? "info";
  const last = i.jobs ? lastReindex(i.jobs, i.slug) : null;
  const when = last ? ago(last.fine ?? last.inizio, i.now) : null;
  const running = (i.jobs ?? []).filter(isActive).length;
  const cycle = i.cycles ? currentCycle(i.cycles) : null;
  return [
    { key: "chunks", value: i.chunks === null ? "—" : String(i.chunks), level: i.chunks === null ? "info" : i.chunks > 0 ? "ok" : "warn", href: "#/altro/reindex" },
    { key: "reindex", value: when ? "" : "—", level: when ? "ok" : "info", href: "#/altro/reindex", ago: when ?? undefined },
    { key: "qdrant", value: "", level: level("qdrant"), href: "#/integrazioni" },
    { key: "ollama", value: "", level: level("ollama"), href: "#/integrazioni" },
    { key: "jobs", value: i.jobs === null ? "—" : String(running), level: i.jobs === null ? "info" : running > 0 ? "warn" : "ok", href: "#/altro/job" },
    { key: "cycle", value: cycle ? `${cycle.id} ${progressLabel(cycle.avanzamento)}` : "—", level: cycle ? "ok" : "info", href: "#/artefatti" },
  ];
}
