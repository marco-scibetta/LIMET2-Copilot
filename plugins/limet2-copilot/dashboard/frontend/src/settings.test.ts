import { describe, expect, it } from "vitest";
import { ApiError, createClient, type KeyValueStore } from "./api";
import { detectDrafts, isLoginEnv, fieldProblems, changeCount, changeSet, envOverrides, groupByArea, type Field, hasTest, isProjectSection, needsReindex, needsRestart, parseDraft, type SaveAnswer, secretOwner, showValue, tabOf, toDraft } from "./settings";

const f = (chiave: string, tipo: Field["tipo"], valore: unknown, extra: Partial<Field> = {}): Field => ({ chiave, tipo, riavvio: false, segreto: false, valore, ...extra });
const answer = (extra: Partial<SaveAnswer> = {}): SaveAnswer => ({ differenze: [], scritto: false, backup: null, riavvio: [], avvisi: [], ...extra });

describe("settings", () => {
  it("u675 drafts parse by type and reject bad numbers", () => {
    expect(parseDraft("int", " 6333 ")).toEqual({ ok: true, value: 6333 });
    expect(parseDraft("int", "-1")).toEqual({ ok: true, value: -1 });
    for (const bad of ["", "12a", "1.5", "abc"]) expect(parseDraft("int", bad)).toEqual({ ok: false });
    expect(parseDraft("bool", true)).toEqual({ ok: true, value: true });
    expect(parseDraft("bool", "true")).toEqual({ ok: false });
    expect(parseDraft("str", " x ")).toEqual({ ok: true, value: " x " });
  });

  it("u676 lists are one entry per line, trimmed, without empty lines", () => {
    expect(parseDraft("list[str]", "a\r\n  b \n\n c")).toEqual({ ok: true, value: ["a", "b", "c"] });
    expect(parseDraft("list[str]", "")).toEqual({ ok: true, value: [] });
    expect(toDraft("list[str]", ["a", "b"])).toBe("a\nb");
    expect(toDraft("list[str]", null)).toBe("");
  });

  it("u677 drafts show values as the editor needs them", () => {
    expect(toDraft("bool", true)).toBe(true);
    expect(toDraft("bool", "x")).toBe(false);
    expect(toDraft("int", 5)).toBe("5");
    expect(toDraft("str", null)).toBe("");
  });

  it("u678 only changed fields are sent", () => {
    const fields = [f("a", "int", 1), f("b", "str", "x"), f("c", "bool", false), f("d", "list[str]", ["p"])];
    const out = changeSet(fields, { a: "1", b: "y", c: false, d: "p\nq" });
    expect(out).toEqual({ values: { b: "y", d: ["p", "q"] }, invalid: [] });
    expect(changeSet(fields, { a: "1", b: "x", c: false, d: "p" }).values).toEqual({});
  });

  it("u679 invalid drafts are reported and never sent", () => {
    const out = changeSet([f("a", "int", 1), f("b", "str", "x")], { a: "zz", b: "y" });
    expect(out).toEqual({ values: { b: "y" }, invalid: ["a"] });
  });

  it("u680 secrets and read-only fields are never part of the change set", () => {
    const fields = [f("db.password", "str", undefined, { segreto: true }), f("general.playground", "bool", false, { sola_lettura: true }), f("ok", "str", "a")];
    const out = changeSet(fields, { "db.password": "hunter2", "general.playground": true, ok: "b" });
    expect(out.values).toEqual({ ok: "b" });
    expect(JSON.stringify(out)).not.toContain("hunter2");
  });

  it("u681 a project secret is stored under its owner key", () => {
    expect(secretOwner("db.password", "my-app")).toBe("db.my-app.password");
    expect(secretOwner("vcs.token", "x")).toBe("vcs.x.token");
  });

  it("u682 restart and Re-index force warnings come from the answer", () => {
    expect(needsRestart(answer({ riavvio: ["infra.qdrant.port"] }))).toBe(true);
    expect(needsRestart(answer())).toBe(false);
    expect(needsReindex(answer({ avvisi: ["serve Re-index force"] }))).toBe(true);
    expect(needsReindex(answer({ avvisi: ["altro avviso"] }))).toBe(false);
    expect(needsReindex(answer({ avvisi: ["il Re-index incrementale basta"] }))).toBe(false);
  });

  it("u683 environment overrides are listed", () => {
    const fields = [f("a", "str", "x", { origine: "variabile", variabile: "LIMET2_A" }), f("b", "str", "y", { origine: "file" }), f("c", "str", "z", { origine: "default" })];
    expect(envOverrides(fields).map((x) => x.variabile)).toEqual(["LIMET2_A"]);
  });

  it("u684 project sections need a project and tests exist only where the server has them", () => {
    expect(isProjectSection("database")).toBe(true);
    expect(isProjectSection("repository")).toBe(true);
    expect(isProjectSection("generale")).toBe(false);
    expect(isProjectSection("hook")).toBe(false);
    expect(hasTest("infrastruttura") && hasTest("database") && hasTest("repository")).toBe(true);
    expect(hasTest("generale") || hasTest("hook") || hasTest("configurazione")).toBe(false);
  });

  it("u685 the tab comes from the path and defaults to general", () => {
    expect(tabOf(["impostazioni", "hook"])).toBe("hook");
    expect(tabOf(["impostazioni", "configurazione"])).toBe("configurazione");
    expect(tabOf(["impostazioni"])).toBe("generale");
    expect(tabOf(["impostazioni", "nope"])).toBe("generale");
  });

  it("u686 values are shown readably", () => {
    expect(showValue(null)).toBe("—");
    expect(showValue(undefined)).toBe("—");
    expect(showValue([])).toBe("[]");
    expect(showValue(["a", "b"])).toBe("a, b");
    expect(showValue(false)).toBe("false");
    expect(showValue(0)).toBe("0");
  });
});

describe("client text download", () => {
  const store: KeyValueStore = { getItem: () => "tok", setItem: () => undefined };

  it("u686b getText returns the raw YAML sent with the token", async () => {
    let seen: RequestInit | undefined;
    const client = createClient(store, async (_u, init) => { seen = init; return new Response("a: 1\n"); });
    expect(await client.getText("/api/config/export")).toBe("a: 1\n");
    expect((seen?.headers as Record<string, string>)["X-Limet-Token"]).toBe("tok");
  });

  it("u686d get still parses JSON", async () => {
    const client = createClient(store, async () => new Response(JSON.stringify({ a: 1 })));
    expect(await client.get("/x")).toEqual({ a: 1 });
  });

  it("u686c getText still turns an error body into an ApiError", async () => {
    const client = createClient(store, async () => new Response(JSON.stringify({ errore: "E", causa: "C", rimedio: "R" }), { status: 500 }));
    await expect(client.getText("/x")).rejects.toBeInstanceOf(ApiError);
  });
});

describe("grouping and change count", () => {
  const f = (chiave: string): Field => ({ chiave, tipo: "str", riavvio: false, segreto: false });
  it("u731 groups by area before the first dot, keeping first-seen order", () => {
    const groups = groupByArea([f("db.host"), f("qdrant.url"), f("db.port"), f("plain")]);
    expect(groups.map((g) => g.area)).toEqual(["db", "qdrant", ""]);
    expect(groups[0].campi.map((x) => x.chiave)).toEqual(["db.host", "db.port"]);
    expect(groupByArea([])).toEqual([]);
  });
  it("u732 the change count adds changed and unparsable drafts", () => {
    expect(changeCount({ values: {}, invalid: [] })).toBe(0);
    expect(changeCount({ values: { a: 1, b: 2 }, invalid: ["c"] })).toBe(3);
  });
});

describe("fieldProblems", () => {
  it("maps each server reason to its key and ignores unknown parts", () => {
    const cause = "general.dashboard.port: deve essere tra 1 e 65535; general.shell: valore non ammesso; altro: x";
    expect(fieldProblems(cause, ["general.dashboard.port", "general.shell"])).toEqual({
      "general.dashboard.port": "deve essere tra 1 e 65535",
      "general.shell": "valore non ammesso",
    });
  });
  it("returns nothing when no key matches", () => {
    expect(fieldProblems("boh", ["a"])).toEqual({});
  });
});
describe("vcs helpers", () => {
  const fields = [{ chiave: "vcs.provider" }, { chiave: "vcs.api_url" }, { chiave: "vcs.repo" }, { chiave: "vcs.mode" }] as Field[];
  it("u897 login variables of Copilot CLI and gh are recognised, any case, trimmed", () => {
    for (const n of ["GITHUB_TOKEN", "gh_token", " COPILOT_GITHUB_TOKEN "]) expect(isLoginEnv(n)).toBe(true);
    for (const n of ["LIMET2_GITHUB_TOKEN", "LIMET2_GITLAB_TOKEN", "", "GITHUB_TOKEN_X"]) expect(isLoginEnv(n)).toBe(false);
  });
  it("u898 detection fills provider, address and repository only, never other fields", () => {
    const answer = { origine: "", salvato: false, suggerimento: { provider: "github", api_url: "https://api.github.com", repo: "acme/w" } };
    expect(detectDrafts(answer, fields)).toEqual({ "vcs.provider": "github", "vcs.api_url": "https://api.github.com", "vcs.repo": "acme/w" });
  });
  it("u899 an empty suggestion gives no drafts and unknown form keys are skipped", () => {
    expect(detectDrafts({ origine: "", salvato: false, suggerimento: {} }, fields)).toEqual({});
    expect(detectDrafts({ origine: "", salvato: false, suggerimento: { provider: "gitlab", repo: "a/b" } }, [{ chiave: "vcs.repo" }] as Field[])).toEqual({ "vcs.repo": "a/b" });
  });
});
