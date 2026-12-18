import { indicators, type DoctorReport, type Level } from "./artifacts";
import { activeJob, isActive, type Job } from "./ops";

export interface Chip {
  key: "qdrant" | "ollama" | "jobs";
  level: Level;
  cause: string;
  href: string;
  count?: number;
}

/** Status chips of the top bar: Qdrant and Ollama always, jobs only while one is running. */
export function chips(report: DoctorReport | null, jobs: Job[] | null): Chip[] {
  const found = indicators(report);
  const area = (key: "qdrant" | "ollama"): Chip => {
    const i = found.find((x) => x.key === key);
    return { key, level: i?.level ?? "info", cause: i?.cause ?? "", href: "#/integrazioni" };
  };
  const running = (jobs ?? []).filter(isActive).length;
  const out: Chip[] = [area("qdrant"), area("ollama")];
  if (running > 0) {
    const job = activeJob(jobs ?? []);
    out.push({ key: "jobs", level: "info", cause: job?.tipo ?? "", href: "#/altro/job", count: running });
  }
  return out;
}

export interface Notice { kind: "info" | "warning" | "error"; text: string; hint?: string }
export interface Toast extends Notice { id: number; expires: number | null }

export const TOAST_MAX = 5;
export const TOAST_TTL: Record<Notice["kind"], number | null> = { info: 5000, warning: 8000, error: null };

/** Adds a notice; an identical visible one is refreshed instead of duplicated, and the list is capped. */
export function addToast(list: Toast[], notice: Notice, now: number, id: number): Toast[] {
  const ttl = TOAST_TTL[notice.kind];
  const expires = ttl === null ? null : now + ttl;
  const same = list.findIndex((t) => t.kind === notice.kind && t.text === notice.text);
  if (same >= 0) return list.map((t, i) => (i === same ? { ...t, expires } : t));
  let next = [...list, { ...notice, id, expires }];
  while (next.length > TOAST_MAX) {
    const drop = next.findIndex((t) => t.kind !== "error");
    next = next.filter((_, i) => i !== (drop >= 0 ? drop : 0));
  }
  return next;
}

export function dismissToast(list: Toast[], id: number): Toast[] {
  return list.filter((t) => t.id !== id);
}

export function expireToasts(list: Toast[], now: number): Toast[] {
  return list.filter((t) => t.expires === null || t.expires > now);
}

/** Milliseconds until the next toast expires; null when none will. */
export function nextExpiry(list: Toast[], now: number): number | null {
  const times = list.map((t) => t.expires).filter((e): e is number => e !== null);
  return times.length ? Math.max(0, Math.min(...times) - now) : null;
}

export interface Entry {
  id: string;
  label: string;
  group: "page" | "project" | "action";
  path?: string[];
  params?: Record<string, string>;
  project?: string;
}

const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/** Entries matching every word of the query; prefix matches first, then by original order. */
export function filterEntries(entries: Entry[], query: string): Entry[] {
  const words = fold(query).split(/\s+/).filter(Boolean);
  if (words.length === 0) return entries;
  const scored = entries.flatMap((e, order) => {
    const label = fold(e.label);
    if (!words.every((w) => label.includes(w))) return [];
    return [{ e, order, rank: label.startsWith(words[0]) ? 0 : 1 }];
  });
  return scored.sort((a, b) => a.rank - b.rank || a.order - b.order).map((s) => s.e);
}

/** Moves the highlighted row with wrap-around; -1 when there is nothing to highlight. */
export function stepIndex(index: number, count: number, delta: number): number {
  if (count <= 0) return -1;
  return (((index + delta) % count) + count) % count;
}
