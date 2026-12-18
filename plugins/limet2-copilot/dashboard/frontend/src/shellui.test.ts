import { describe, expect, it } from "vitest";
import type { DoctorReport } from "./artifacts";
import { ICONS } from "./icons";
import { PAGES } from "./router";
import { addToast, chips, dismissToast, expireToasts, filterEntries, nextExpiry, stepIndex, TOAST_MAX, type Entry, type Toast } from "./shellui";

const report = (q: "ok" | "warn" | "error", o: "ok" | "warn" | "error"): DoctorReport => ({
  summary: {},
  checks: [
    { id: "qdrant", title: "Qdrant", status: q, cause: "qc", remedy: "", command: "" },
    { id: "ollama", title: "Ollama", status: o, cause: "oc", remedy: "", command: "" },
  ],
});
const job = (id: string, stato: string) => ({ id, stato, tipo: "reindex", inizio: id });

describe("T79 status chips", () => {
  it("u693 shows Qdrant and Ollama with their own level and cause", () => {
    const out = chips(report("ok", "error"), []);
    expect(out.map((c) => [c.key, c.level, c.cause])).toEqual([["qdrant", "ok", "qc"], ["ollama", "error", "oc"]]);
  });
  it("u694 degrades to unknown when the diagnostics call failed", () => {
    expect(chips(null, null).map((c) => c.level)).toEqual(["info", "info"]);
  });
  it("u695 adds the jobs chip only while a job is active, with the count", () => {
    expect(chips(null, [job("a", "ok"), job("b", "errore")]).map((c) => c.key)).toEqual(["qdrant", "ollama"]);
    const out = chips(null, [job("a", "in corso"), job("b", "in coda"), job("c", "ok")]);
    expect(out[2]).toMatchObject({ key: "jobs", count: 2, href: "#/altro/job" });
  });
});

describe("T79 toasts", () => {
  const n = (kind: "info" | "warning" | "error", text: string = kind) => ({ kind, text });
  it("u696 errors stay until dismissed, other kinds expire", () => {
    const list = addToast(addToast(addToast([], n("error"), 1000, 1), n("info"), 1000, 2), n("warning"), 1000, 3);
    expect(list.map((t) => t.expires)).toEqual([null, 6000, 9000]);
    expect(expireToasts(list, 6000).map((t) => t.id)).toEqual([1, 3]);
    expect(expireToasts(list, 99999).map((t) => t.id)).toEqual([1]);
  });
  it("u697 an identical notice is refreshed, not duplicated", () => {
    const first = addToast([], n("info", "x"), 0, 1);
    const again = addToast(first, n("info", "x"), 4000, 2);
    expect(again).toHaveLength(1);
    expect(again[0]).toMatchObject({ id: 1, expires: 9000 });
  });
  it("u698 the list is capped and errors are dropped last", () => {
    let list: Toast[] = addToast([], n("error", "keep"), 0, 0);
    for (let i = 1; i <= TOAST_MAX + 2; i++) list = addToast(list, n("info", `i${i}`), 0, i);
    expect(list).toHaveLength(TOAST_MAX);
    expect(list[0].text).toBe("keep");
    expect(list[list.length - 1].text).toBe(`i${TOAST_MAX + 2}`);
  });
  it("u699 dismiss removes only that id and nextExpiry tracks the soonest", () => {
    const list = addToast(addToast([], n("warning"), 0, 1), n("info"), 0, 2);
    expect(dismissToast(list, 1).map((t) => t.id)).toEqual([2]);
    expect(nextExpiry(list, 1000)).toBe(4000);
    expect(nextExpiry(addToast([], n("error"), 0, 1), 0)).toBeNull();
    expect(nextExpiry([], 0)).toBeNull();
  });
});

describe("T79 palette", () => {
  const entries: Entry[] = [
    { id: "1", label: "Impostazioni", group: "page" },
    { id: "2", label: "Re-index del progetto", group: "action" },
    { id: "3", label: "Progetto Pàgina", group: "project" },
  ];
  it("u700 an empty query returns everything in order", () => {
    expect(filterEntries(entries, "  ").map((e) => e.id)).toEqual(["1", "2", "3"]);
  });
  it("u701 matches every word, ignoring case and accents", () => {
    expect(filterEntries(entries, "pagina").map((e) => e.id)).toEqual(["3"]);
    expect(filterEntries(entries, "RE-INDEX prog").map((e) => e.id)).toEqual(["2"]);
    expect(filterEntries(entries, "zzz")).toEqual([]);
  });
  it("u702 prefix matches come before inner matches", () => {
    expect(filterEntries(entries, "pro").map((e) => e.id)).toEqual(["3", "2"]);
  });
  it("u703 the highlight wraps around and is -1 on an empty list", () => {
    expect(stepIndex(2, 3, 1)).toBe(0);
    expect(stepIndex(0, 3, -1)).toBe(2);
    expect(stepIndex(0, 0, 1)).toBe(-1);
  });
});

describe("T79 icons", () => {
  it("u704 every page has an icon", () => {
    for (const p of PAGES) expect(Object.keys(ICONS)).toContain(p);
  });
});
