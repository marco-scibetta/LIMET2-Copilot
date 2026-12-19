import { describe, expect, it } from "vitest";
import { activeJob, estimateMinutes, history, isActive, jobLevel, jobPercent, nextPoll, qdrantControls, reindexBody, sectionOf, visibleLog, type Job } from "./ops";

const job = (id: string, stato: string, inizio = "2026-01-01T00:00:00"): Job => ({ id, stato, inizio });

describe("ops", () => {
  it("u663 active means queued or running only", () => {
    expect(isActive(job("a", "in coda"))).toBe(true);
    expect(isActive(job("a", "in corso"))).toBe(true);
    for (const s of ["ok", "errore", "annullato", "interrotto"]) expect(isActive(job("a", s))).toBe(false);
    expect(isActive(null)).toBe(false);
  });

  it("u664 history is newest first and capped at 20", () => {
    const many = Array.from({ length: 25 }, (_, i) => job(`j${String(i).padStart(2, "0")}`, "ok", `2026-01-01T00:00:${String(i).padStart(2, "0")}`));
    const h = history(many);
    expect(h).toHaveLength(20);
    expect(h[0].id).toBe("j24");
    expect(h[19].id).toBe("j05");
    expect(history([])).toEqual([]);
  });

  it("u665 the active job is found among finished ones, or null", () => {
    expect(activeJob([job("a", "ok", "2026-01-02"), job("b", "in corso", "2026-01-01")])?.id).toBe("b");
    expect(activeJob([job("a", "ok")])).toBeNull();
  });

  it("u666 job progress is a clamped percentage, null when unknown", () => {
    expect(jobPercent({ ...job("a", "in corso"), n: 1, totale: 4 })).toBe(25);
    expect(jobPercent({ ...job("a", "in corso"), n: 9, totale: 4 })).toBe(100);
    expect(jobPercent({ ...job("a", "in corso"), n: 1, totale: 0 })).toBeNull();
    expect(jobPercent(job("a", "in corso"))).toBeNull();
    expect(jobPercent({ ...job("a", "in corso"), n: 0, totale: 4 })).toBe(0);
  });

  it("u667 job states map to levels", () => {
    expect([jobLevel("ok"), jobLevel("errore"), jobLevel("annullato"), jobLevel("interrotto"), jobLevel("in corso")]).toEqual(["ok", "error", "warn", "warn", "info"]);
  });

  it("u668 qdrant buttons follow the state", () => {
    expect(qdrantControls({ gestito: true, stato: "attivo", raggiungibile: true })).toEqual({ start: false, stop: true, restart: true, blocked: null });
    expect(qdrantControls({ gestito: true, stato: "fermo", raggiungibile: false })).toEqual({ start: true, stop: false, restart: false, blocked: null });
    expect(qdrantControls(null)).toEqual({ start: false, stop: false, restart: false, blocked: null });
  });

  it("u669 an external server or a foreign program on the port disables every button", () => {
    expect(qdrantControls({ gestito: false, stato: "attivo", raggiungibile: true })).toEqual({ start: false, stop: false, restart: false, blocked: "external" });
    expect(qdrantControls({ gestito: true, stato: "estraneo", raggiungibile: true })).toEqual({ start: false, stop: false, restart: false, blocked: "foreign" });
  });

  it("u670 the estimate rounds up to whole minutes and is null when unknown", () => {
    const base = { progetto: "p", chunk: 10, serve_conferma: true };
    expect(estimateMinutes({ ...base, minuti: 12.2, stimabile: true })).toBe(13);
    expect(estimateMinutes({ ...base, minuti: 0.1, stimabile: true })).toBe(1);
    expect(estimateMinutes({ ...base, minuti: null, stimabile: false })).toBeNull();
    expect(estimateMinutes({ ...base, minuti: 5, stimabile: false })).toBeNull();
  });

  it("u671 the re-index body carries the mode, the project only when set and confirm only on the second call", () => {
    expect(reindexBody("force", "my-app", false)).toEqual({ mode: "force", project: "my-app" });
    expect(reindexBody("clean", null, true)).toEqual({ mode: "clean", confirm: true });
    expect("confirm" in reindexBody("force", "p", false)).toBe(false);
  });

  it("u672 the section comes from the second path segment and defaults to re-index", () => {
    expect(sectionOf(["altro", "job"])).toBe("job");
    expect(sectionOf(["altro", "informazioni"])).toBe("informazioni");
    expect(sectionOf(["altro"])).toBe("reindex");
    expect(sectionOf(["altro", "playground"])).toBe("reindex");
  });

  it("u673 the log keeps polling while the job runs", () => {
    expect(nextPoll(job("a", "in corso"), false)).toBe(1500);
    expect(nextPoll(job("a", "in coda"), true)).toBe(1500);
  });

  it("u674 after the end the log is drained once more, then polling stops", () => {
    expect(nextPoll(job("a", "ok"), true)).toBe(0);
    expect(nextPoll(job("a", "annullato"), false)).toBeNull();
    expect(nextPoll(null, false)).toBeNull();
  });
});

describe("visibleLog", () => {
  it("hides progress markers and keeps the human lines", () => {
    const raw = "@@progress phase=a n=1 total=4\nProgetto registrato\n@@progress phase=b\n@@progress phase=c\nfatto\n";
    expect(visibleLog(raw)).toBe("Progetto registrato\nfatto");
  });
  it("returns an empty string for markers only", () => {
    expect(visibleLog("@@progress phase=a\n")).toBe("");
  });
});
