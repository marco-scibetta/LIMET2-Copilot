import { describe, expect, it } from "vitest";
import { type Cycle, type DoctorCheck, bySeverity, filterCycles, indicators, missingDocs, orderCycles, percent, problemCount, progressLabel, resumeCommand, sessionsVisible } from "./artifacts";
import { parseInline, parseMarkdown, safeHref } from "./markdown";

const cycle = (id: string, stato: "attivo" | "archiviato"): Cycle => ({ id, stato, documenti: [], mancanti: [], avanzamento: null });
const check = (id: string, status: DoctorCheck["status"], title = id): DoctorCheck => ({ id, title, status, cause: `cause-${id}`, remedy: "", command: "" });

describe("artifacts", () => {
  it("u655 percent rounds and tolerates missing or empty totals", () => {
    expect(percent({ fatti: 1, totale: 3 })).toBe(33);
    expect(percent({ fatti: 2, totale: 3 })).toBe(67);
    expect(percent({ fatti: 0, totale: 0 })).toBeNull();
    expect(percent(null)).toBeNull();
    expect(progressLabel({ fatti: 2, totale: 5 })).toBe("2/5");
    expect(progressLabel(null)).toBe("—");
  });

  it("u656 active cycles come first, then archived, each sorted by id", () => {
    const ids = orderCycles([cycle("0002", "archiviato"), cycle("0005", "attivo"), cycle("0001", "archiviato"), cycle("0004", "attivo")]).map((c) => c.id);
    expect(ids).toEqual(["0004", "0005", "0001", "0002"]);
  });

  it("u657 missing docs are only those expected and absent", () => {
    const c = { ...cycle("x", "attivo"), documenti: [
      { nome: "A.md", presente: false, atteso: true },
      { nome: "B.md", presente: true, atteso: true },
      { nome: "C.md", presente: false, atteso: false },
    ] };
    expect(missingDocs(c)).toEqual(["A.md"]);
  });

  it("u658 the sessions block is hidden unless Copilot answered with sessions", () => {
    expect(sessionsVisible(null)).toBe(false);
    expect(sessionsVisible({ disponibile: false, sessioni: [] })).toBe(false);
    expect(sessionsVisible({ disponibile: false, sessioni: [{ resumeId: "a" }] })).toBe(false);
    expect(sessionsVisible({ disponibile: true, sessioni: [] })).toBe(false);
    expect(sessionsVisible({ disponibile: true, sessioni: [{ resumeId: "a" }] })).toBe(true);
  });

  it("u659 resume command quotes root and id for both shells", () => {
    expect(resumeCommand("C:\\My $dir", "id`1", "powershell")).toBe('copilot -C "C:\\My `$dir" --resume "id``1"');
    expect(resumeCommand("/a b/it's", "s1", "bash")).toBe("copilot -C '/a b/it'\\''s' --resume 's1'");
  });

  it("u660 indicators group checks and show the worst level", () => {
    const out = indicators({ checks: [check("uv", "ok"), check("venv", "error"), check("qdrant", "warn"), check("other", "error")], summary: {} });
    expect(out.map((i) => [i.key, i.level])).toEqual([["env", "error"], ["qdrant", "warn"]]);
    expect(out[0].cause).toBe("cause-venv");
    expect(indicators(null)).toEqual([]);
    expect(problemCount({ checks: [check("a", "ok"), check("b", "info"), check("c", "warn"), check("d", "error")], summary: {} })).toBe(2);
    expect(problemCount(null)).toBe(0);
  });
});

describe("markdown", () => {
  it("u661 unsafe links stay plain text and no raw html survives as a node", () => {
    expect(safeHref("javascript:alert(1)")).toBeNull();
    expect(safeHref("data:text/html,x")).toBeNull();
    expect(safeHref("https://a.b")).toBe("https://a.b");
    expect(safeHref("./x.md")).toBe("./x.md");
    expect(parseInline("[x](javascript:evil)")).toEqual([{ kind: "text", text: "[x](javascript:evil)" }]);
    expect(parseInline("[ok](https://a.b)")).toEqual([{ kind: "link", text: "ok", href: "https://a.b" }]);
    const blocks = parseMarkdown("<script>alert(1)</script>");
    expect(blocks).toEqual([{ kind: "paragraph", inline: [{ kind: "text", text: "<script>alert(1)</script>" }] }]);
  });

  it("u662 blocks: headings, lists, code, table, quote, rule, empty input", () => {
    expect(parseMarkdown("")).toEqual([]);
    const md = "# T\n\ntext **b** `c`\n\n- a\n- b\n\n1. x\n\n```\ncode\n```\n\n> q\n\n---\n\n| h1 | h2 |\n|---|---|\n| 1 | 2 |\n";
    const kinds = parseMarkdown(md).map((b) => b.kind);
    expect(kinds).toEqual(["heading", "paragraph", "list", "list", "code", "quote", "rule", "table"]);
    const [h, , ul, ol, code, , , table] = parseMarkdown(md);
    expect(h).toMatchObject({ level: 1 });
    expect(ul).toMatchObject({ ordered: false });
    expect((ul as { items: unknown[] }).items).toHaveLength(2);
    expect(ol).toMatchObject({ ordered: true });
    expect(code).toEqual({ kind: "code", text: "code" });
    expect((table as { rows: unknown[] }).rows).toHaveLength(1);
    expect(parseMarkdown("- a\n1. b").map((b) => b.kind)).toEqual(["list", "list"]);
    expect(parseMarkdown("a\rb")).toEqual([{ kind: "paragraph", inline: [{ kind: "text", text: "a b" }] }]);
    expect(parseMarkdown("a\r\nb")).toEqual([{ kind: "paragraph", inline: [{ kind: "text", text: "a b" }] }]);
  });

  it("u662b real-world documents: nested bold, nested lists, checkboxes, headerless tables, comments, bare urls", () => {
    const strong = parseInline("**Stato**: `ok` e **`T1` fatto**")[4] as { kind: string; inline: { kind: string }[] };
    expect(strong.kind).toBe("strong");
    expect(strong.inline.map((n) => n.kind)).toEqual(["code", "text"]);
    const [list] = parseMarkdown("- a\n  - b\n    cont\n- [ ] c\n- [x] d\n");
    expect(list).toMatchObject({ kind: "list", depth: [0, 1, 0, 0] });
    expect((list as { items: { text: string }[][] }).items.map((it) => it[0].text)).toEqual(["a", "b cont", "☐ c", "☑ d"]);
    const [table] = parseMarkdown("| T1 | **x** |\n| T2 | y |");
    expect(table).toMatchObject({ kind: "table", header: [] });
    expect((table as { rows: unknown[] }).rows).toHaveLength(2);
    expect(parseMarkdown("a\n<!-- nascosto\nriga -->\nb").map((b) => b.kind)).toEqual(["paragraph", "paragraph"]);
    expect(parseMarkdown("a <!-- x --> b")).toEqual([{ kind: "paragraph", inline: [{ kind: "text", text: "a  b" }] }]);
    expect(parseInline("vedi https://a.b/c.")[1]).toMatchObject({ kind: "link", href: "https://a.b/c." });
    expect(parseMarkdown("  ```\nx\n  ```")).toEqual([{ kind: "code", text: "x" }]);
  });
});

describe("T81 filterCycles", () => {
  const withDocs = (id: string, stato: "attivo" | "archiviato", names: string[]): Cycle => ({ ...cycle(id, stato), documenti: names.map((nome) => ({ nome, presente: true, atteso: true })) });
  const all = [withDocs("0004-ciclo", "archiviato", ["PLAN.md"]), withDocs("0005-dashboard", "attivo", ["SPEC-dashboard.md", "TASK_LIST.md"])];
  it("u719 the scope keeps only that state and all keeps both", () => {
    expect(filterCycles(all, "all", "").map((c) => c.id)).toEqual(["0004-ciclo", "0005-dashboard"]);
    expect(filterCycles(all, "attivo", "").map((c) => c.id)).toEqual(["0005-dashboard"]);
    expect(filterCycles(all, "archiviato", "").map((c) => c.id)).toEqual(["0004-ciclo"]);
  });
  it("u720 the text matches id or document names, every word, any case", () => {
    expect(filterCycles(all, "all", "PLAN").map((c) => c.id)).toEqual(["0004-ciclo"]);
    expect(filterCycles(all, "all", "task dashboard").map((c) => c.id)).toEqual(["0005-dashboard"]);
    expect(filterCycles(all, "all", "plan dashboard")).toEqual([]);
    expect(filterCycles(all, "all", "   ").length).toBe(2);
  });
  it("u721 scope and text combine", () => {
    expect(filterCycles(all, "attivo", "plan")).toEqual([]);
  });
});

describe("bySeverity", () => {
  it("u725 errors first, then warnings, unknown, ok; stable on ties", () => {
    const items = [{ n: "a", level: "ok" }, { n: "b", level: "warn" }, { n: "c" }, { n: "d", level: "error" }, { n: "e", level: "warn" }, { n: "f", level: "error" }];
    expect(bySeverity(items).map((i) => i.n)).toEqual(["d", "f", "b", "e", "c", "a"]);
    expect(items[0].n).toBe("a");
    expect(bySeverity([])).toEqual([]);
  });
});
