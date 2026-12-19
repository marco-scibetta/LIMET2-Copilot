export interface Job {
  id: string;
  tipo?: string;
  progetto?: string | null;
  stato: string;
  inizio?: string;
  fine?: string | null;
  codice?: number | null;
  fase?: string | null;
  n?: number | null;
  totale?: number | null;
}

export const HISTORY_LIMIT = 20;
const ACTIVE = ["in coda", "in corso"];

export const isActive = (job: Job | null | undefined): boolean => !!job && ACTIVE.includes(job.stato);

/** The most recent jobs first, capped like the job store keeps them. */
export function history(jobs: Job[]): Job[] {
  return [...jobs].sort((a, b) => (b.inizio ?? "").localeCompare(a.inizio ?? "") || b.id.localeCompare(a.id)).slice(0, HISTORY_LIMIT);
}

/** Hides the machine-readable progress markers, which already drive the progress bar. */
export function visibleLog(raw: string): string {
  return raw.split("\n").filter((line) => !line.startsWith("@@progress")).join("\n").replace(/\n{3,}/g, "\n\n").trim();
}

export function activeJob(jobs: Job[]): Job | null {
  return history(jobs).find(isActive) ?? null;
}

export function jobPercent(job: Job): number | null {
  if (job.n == null || job.totale == null || job.totale <= 0) return null;
  return Math.min(100, Math.round((job.n / job.totale) * 100));
}

export type Level = "ok" | "warn" | "error" | "info";

export function jobLevel(stato: string): Level {
  if (stato === "ok") return "ok";
  if (stato === "errore") return "error";
  if (stato === "annullato" || stato === "interrotto") return "warn";
  return "info";
}

export interface QdrantState { gestito: boolean; stato: string; raggiungibile: boolean }
export interface QdrantControls { start: boolean; stop: boolean; restart: boolean; blocked: "external" | "foreign" | null }

/** Which Qdrant buttons make sense: nothing for an external server or a foreign program on the port. */
export function qdrantControls(s: QdrantState | null): QdrantControls {
  if (!s) return { start: false, stop: false, restart: false, blocked: null };
  if (!s.gestito) return { start: false, stop: false, restart: false, blocked: "external" };
  if (s.stato === "estraneo") return { start: false, stop: false, restart: false, blocked: "foreign" };
  const running = s.stato === "attivo";
  return { start: !running, stop: running, restart: running, blocked: null };
}

export interface EstimateView { progetto: string; chunk: number; minuti: number | null; stimabile: boolean; serve_conferma: boolean }

/** Whole minutes, rounded up; null when the speed of this machine is still unknown. */
export function estimateMinutes(e: EstimateView): number | null {
  return e.stimabile && e.minuti !== null ? Math.max(1, Math.ceil(e.minuti)) : null;
}

export interface ReindexAnswer {
  conferma_richiesta: boolean;
  stime: EstimateView[];
  avviati: Job[];
  rifiutati: { progetto: string; errore: string; causa: string }[];
}

export type ReindexMode = "incremental" | "force" | "clean";
export const MODES: ReindexMode[] = ["incremental", "force", "clean"];

export function reindexBody(mode: ReindexMode, project: string | null, confirm: boolean): Record<string, unknown> {
  const body: Record<string, unknown> = { mode };
  if (project) body.project = project;
  if (confirm) body.confirm = true;
  return body;
}

export const SECTIONS = ["reindex", "analizza", "diagnostica", "setup", "job", "informazioni"] as const;
export type Section = (typeof SECTIONS)[number];

export function sectionOf(path: string[]): Section {
  return (SECTIONS as readonly string[]).includes(path[1]) ? (path[1] as Section) : "reindex";
}

/** Next poll delay for a running job's log; stops (null) once the job ended and the last chunk was read. */
export function nextPoll(job: Job | null, gotText: boolean): number | null {
  if (isActive(job)) return 1500;
  return gotText ? 0 : null;
}
