export interface Hit {
  punteggio: number;
  testo: string;
  fonte: string;
  titolo: string;
  chunk: number;
  totale: number;
  progetto: string;
}

export interface Segment {
  text: string;
  hit: boolean;
}

/** Splits an excerpt so that the words of the query can be highlighted (case-insensitive). */
export function highlight(text: string, query: string): Segment[] {
  const words = [...new Set(query.split(/\s+/).filter((w) => w.length >= 2))];
  if (!words.length || !text) return [{ text, hit: false }];
  const pattern = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return text
    .split(pattern)
    .filter((part) => part !== "")
    .map((part) => ({ text: part, hit: words.some((w) => w.toLowerCase() === part.toLowerCase()) }));
}

export function excerpt(text: string, max = 280): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length <= max ? flat : flat.slice(0, max).trimEnd() + "…";
}

export function clampLimit(value: number): number {
  if (!Number.isFinite(value)) return 5;
  return Math.min(20, Math.max(1, Math.trunc(value)));
}
