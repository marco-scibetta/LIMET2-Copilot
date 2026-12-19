import { describe, expect, it } from "vitest";
import type { Cycle, DoctorReport } from "./artifacts";
import { ago, currentCycle, lastReindex, nextStep, projectJobs, tiles } from "./overview";

const NOW = Date.parse("2026-12-18T12:00:00+00:00");
const job = (id: string, stato: string, extra: object = {}) => ({ id, stato, tipo: "reindex", progetto: "p", inizio: `2026-12-18T10:0${id}:00+00:00`, ...extra });
const cycle = (id: string, stato: "attivo" | "archiviato", docs: [string, boolean, boolean][], p: [number, number] | null = null): Cycle => ({
  id, stato, mancanti: [], avanzamento: p ? { fatti: p[0], totale: p[1] } : null,
  documenti: docs.map(([nome, presente, atteso]) => ({ nome, presente, atteso })),
});
const report = (q: "ok" | "error"): DoctorReport => ({ summary: {}, checks: [{ id: "qdrant", title: "Qdrant", status: q, cause: "", remedy: "", command: "" }] });

describe("T80 time and jobs", () => {
  it("u707 ago picks the unit at the boundaries and rejects bad input", () => {
    const at = (min: number) => ago(new Date(NOW - min * 60000).toISOString(), NOW);
    expect(at(0)).toEqual({ unit: "now", n: 0 });
    expect(at(1)).toEqual({ unit: "min", n: 1 });
    expect(at(59)).toEqual({ unit: "min", n: 59 });
    expect(at(60)).toEqual({ unit: "h", n: 1 });
    expect(at(1439)).toEqual({ unit: "h", n: 23 });
    expect(at(1440)).toEqual({ unit: "d", n: 1 });
    expect(ago("not a date", NOW)).toBeNull();
    expect(ago(null, NOW)).toBeNull();
    expect(ago(new Date(NOW + 5 * 60000).toISOString(), NOW)).toEqual({ unit: "now", n: 0 });
  });
  it("u708 projectJobs keeps this project and project-less jobs, newest first, capped", () => {
    const jobs = [job("1", "ok"), job("2", "ok", { progetto: "other" }), job("3", "ok", { progetto: null }), job("4", "ok")];
    expect(projectJobs(jobs, "p").map((j) => j.id)).toEqual(["4", "3", "1"]);
    expect(projectJobs(jobs, "p", 2).map((j) => j.id)).toEqual(["4", "3"]);
  });
  it("u709 lastReindex needs a successful reindex of the same project", () => {
    const jobs = [job("1", "ok"), job("5", "errore"), job("6", "ok", { tipo: "doctor" }), job("7", "ok", { progetto: "other" })];
    expect(lastReindex(jobs, "p")?.id).toBe("1");
    expect(lastReindex([job("5", "errore")], "p")).toBeNull();
  });
});

describe("T80 cycle", () => {
  it("u710 nextStep is the first expected document that is missing", () => {
    const c = cycle("0001", "attivo", [["a", true, true], ["b", false, false], ["c", false, true], ["d", false, true]]);
    expect(nextStep(c)).toBe("c");
    expect(nextStep(cycle("0002", "attivo", [["a", true, true]]))).toBeNull();
    expect(nextStep(null)).toBeNull();
  });
  it("u711 currentCycle ignores archived cycles", () => {
    expect(currentCycle([cycle("0001", "archiviato", []), cycle("0002", "attivo", [])])?.id).toBe("0002");
    expect(currentCycle([cycle("0001", "archiviato", [])])).toBeNull();
  });
});

describe("T80 tiles", () => {
  const base = { slug: "p", chunks: 120, report: report("ok"), jobs: [job("1", "ok", { fine: "2026-12-18T11:30:00+00:00" })], cycles: [cycle("0005", "attivo", [], [3, 8])], now: NOW };
  const by = (t: ReturnType<typeof tiles>, key: string) => t.find((x) => x.key === key)!;
  it("u712 a healthy project fills every tile", () => {
    const t = tiles(base);
    expect(t.map((x) => x.key)).toEqual(["chunks", "reindex", "qdrant", "ollama", "jobs", "cycle"]);
    expect(by(t, "chunks")).toMatchObject({ value: "120", level: "ok" });
    expect(by(t, "reindex").ago).toEqual({ unit: "min", n: 30 });
    expect(by(t, "qdrant").level).toBe("ok");
    expect(by(t, "cycle").value).toBe("0005 3/8");
    expect(by(t, "cycle").level).toBe("ok");
  });
  it("u713 each tile degrades alone when its source is missing", () => {
    const t = tiles({ ...base, report: null, jobs: null, cycles: null, chunks: null });
    expect(by(t, "chunks")).toMatchObject({ value: "—", level: "info" });
    expect(by(t, "reindex")).toMatchObject({ value: "—", level: "info" });
    expect(by(t, "qdrant").level).toBe("info");
    expect(by(t, "jobs")).toMatchObject({ value: "—", level: "info" });
    expect(by(t, "cycle").value).toBe("—");
    expect(by(t, "cycle").level).toBe("info");
    expect(by(tiles({ ...base, report: null }), "chunks").level).toBe("ok");
  });
  it("u714 zero chunks warn and a running job is counted", () => {
    expect(by(tiles({ ...base, chunks: 0 }), "chunks").level).toBe("warn");
    const t = tiles({ ...base, jobs: [job("1", "in corso"), job("2", "in coda"), job("3", "ok")] });
    expect(by(t, "jobs")).toMatchObject({ value: "2", level: "warn" });
    expect(by(tiles(base), "jobs")).toMatchObject({ value: "0", level: "ok" });
  });
  it("u715 a failing Qdrant shows as an error tile linking to Integrazioni", () => {
    expect(by(tiles({ ...base, report: report("error") }), "qdrant")).toMatchObject({ level: "error", href: "#/integrazioni" });
  });
});
