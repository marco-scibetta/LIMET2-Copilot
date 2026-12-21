import { describe, expect, it } from "vitest";
import { ApiError, createClient, describeFailure, readToken, takeToken, TOKEN_KEY, type KeyValueStore } from "./api";
import { buildHash, languageHash, pageHash, pageOf, parseHash, projectHash, shortcutTarget } from "./router";
import { DICTIONARIES, normalizeLang, translate } from "./i18n";

function memory(): KeyValueStore & { data: Record<string, string> } {
  const data: Record<string, string> = {};
  return { data, getItem: (k) => (k in data ? data[k] : null), setItem: (k, v) => { data[k] = v; } };
}

describe("token", () => {
  it("u627 moves the fragment token into the store and strips it from the URL", () => {
    const store = memory();
    expect(takeToken("#t=abc%2Bdef", store)).toBe("");
    expect(store.data[TOKEN_KEY]).toBe("abc+def");
  });
  it("u628 keeps the rest of the fragment after the token", () => {
    const store = memory();
    expect(takeToken("#t=tok&/impostazioni/repository?progetto=x", store)).toBe("#/impostazioni/repository?progetto=x");
    expect(readToken(store)).toBe("tok");
  });
  it("u629 leaves a fragment without token alone and stores nothing", () => {
    const store = memory();
    expect(takeToken("#/cerca", store)).toBe("#/cerca");
    expect(readToken(store)).toBe("");
  });
});

describe("client", () => {
  const reply = (status: number, body: unknown) => async () => new Response(JSON.stringify(body), { status });
  it("u630 sends the token header and the JSON body", async () => {
    const store = memory();
    store.setItem(TOKEN_KEY, "tok");
    let seen: RequestInit | undefined;
    const client = createClient(store, async (_u, init) => { seen = init; return new Response("{\"ok\":true}"); });
    await client.put("/api/x", { a: 1 });
    expect((seen!.headers as Record<string, string>)["X-Limet-Token"]).toBe("tok");
    expect(seen!.method).toBe("PUT");
    expect(seen!.body).toBe("{\"a\":1}");
  });
  it("u631 translates an error body into errore, causa and rimedio", async () => {
    const client = createClient(memory(), reply(422, { errore: "E", causa: "C", rimedio: "R" }));
    const error = (await client.get("/api/x").catch((e) => e)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.failure).toEqual({ status: 422, errore: "E", causa: "C", rimedio: "R" });
  });
  it("u632 gives a remedy for 401 and survives a body that is not JSON", () => {
    const failure = describeFailure(401, null);
    expect(failure.errore).toBe("HTTP 401");
    expect(failure.rimedio).toContain("limet-dashboard");
  });
  it("u633 reports an unreachable dashboard", async () => {
    const client = createClient(memory(), async () => { throw new TypeError("down"); });
    const error = (await client.get("/api/x").catch((e) => e)) as ApiError;
    expect(error.failure.status).toBe(0);
    expect(error.failure.rimedio).toContain("limet-dashboard");
  });
});

describe("router", () => {
  it("u634 parses path and query of a direct link", () => {
    expect(parseHash("#/impostazioni/repository?progetto=my-app")).toEqual({ path: ["impostazioni", "repository"], params: { progetto: "my-app" } });
  });
  it("u635 decodes encoded segments and values", () => {
    expect(parseHash("#/artefatti?progetto=a%20b").params.progetto).toBe("a b");
  });
  it("u636 build and parse round-trip, dropping empty parameters", () => {
    const hash = buildHash(["cerca"], { progetto: "x y", vuoto: "" });
    expect(hash).toBe("#/cerca?progetto=x%20y");
    expect(parseHash(hash)).toEqual({ path: ["cerca"], params: { progetto: "x y" } });
  });
  it("u637 unknown or empty routes fall back to home", () => {
    expect(pageOf(parseHash(""))).toBe("home");
    expect(pageOf(parseHash("#/boh"))).toBe("home");
    expect(pageOf(parseHash("#/altro/job"))).toBe("altro");
  });
  it("u638 shortcuts need Ctrl and map to new and settings; Ctrl+K belongs to the palette", () => {
    expect(shortcutTarget({ ctrl: true, key: "k" })).toBeNull();
    expect(shortcutTarget({ ctrl: true, key: "n" })).toEqual(["nuovo"]);
    expect(shortcutTarget({ ctrl: true, key: "," })).toEqual(["impostazioni", "generale"]);
    expect(shortcutTarget({ ctrl: false, key: "k" })).toBeNull();
    expect(shortcutTarget({ ctrl: true, key: "x" })).toBeNull();
  });
  it("u987 Manuale uses its canonical index route in primary navigation", () => {
    expect(pageHash("manuale")).toBe("#/manuale/index?lingua=it");
    expect(pageHash("manuale", "pg_shop", "en")).toBe("#/manuale/index?progetto=pg_shop&lingua=en");
  });
  it("u988 changing project preserves the page and replaces progetto in the route", () => {
    const route = parseHash("#/playground?progetto=pg_shop&ancora=pg-02");
    expect(projectHash(route, "pg_lib")).toBe("#/playground?progetto=pg_lib&ancora=pg-02");
  });
  it("u989 changing UI language rewrites the guide language without changing manual language", () => {
    const guide = parseHash("#/documentazione/guide/workflow?lingua=it&ancora=ciclo&progetto=pg_shop");
    const manual = parseHash("#/manuale/index?progetto=pg_shop");
    expect(languageHash(guide, "en")).toBe("#/documentazione/guide/workflow?lingua=en&ancora=ciclo&progetto=pg_shop");
    expect(languageHash(manual, "en")).toBe("#/manuale/index?progetto=pg_shop&lingua=en");
  });
});

describe("i18n", () => {
  it("u639 Italian and English have exactly the same keys", () => {
    expect(Object.keys(DICTIONARIES.en).sort()).toEqual(Object.keys(DICTIONARIES.it).sort());
  });
  it("u640 no string is empty in either language", () => {
    for (const dict of Object.values(DICTIONARIES)) for (const text of Object.values(dict)) expect(text.trim()).not.toBe("");
  });
  it("u641 translate returns the text of the requested language", () => {
    expect(translate("it", "nav.home")).toBe("Home");
    expect(translate("en", "nav.nuovo")).toBe("New");
  });
  it("u642 any value other than en normalizes to Italian", () => {
    expect(normalizeLang("en")).toBe("en");
    expect(normalizeLang("fr")).toBe("it");
    expect(normalizeLang(undefined)).toBe("it");
  });
});
