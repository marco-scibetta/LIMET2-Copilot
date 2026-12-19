import { describe, expect, it } from "vitest";
import { buildCommand, quote, resolveShell, type Shell } from "./commands";
import { clampLimit, excerpt, highlight } from "./search";
import { emptyWizard, initPayload, isAbsolutePath, slugPreview, stepProblem } from "./wizard";

/** Reads one quoted argument back the way the shell would, failing if anything stays outside the quotes. */
function unquote(arg: string, shell: Shell): string {
  let out = "";
  let i = 0;
  if (shell === "bash") {
    while (i < arg.length) {
      if (arg.startsWith("'", i)) {
        const end = arg.indexOf("'", i + 1);
        out += arg.slice(i + 1, end);
        i = end + 1;
      } else if (arg.startsWith("\\'", i)) {
        out += "'";
        i += 2;
      } else throw new Error(`unquoted text at ${i}: ${arg}`);
    }
    return out;
  }
  if (!arg.startsWith('"') || !arg.endsWith('"')) throw new Error("not quoted");
  const body = arg.slice(1, -1);
  while (i < body.length) {
    const c = body[i];
    if (c === "`") { out += body[i + 1]; i += 2; continue; }
    if (c === '"' || c === "$" || /[\u201c\u201d\u201e\u201f]/.test(c)) throw new Error(`unescaped ${c}`);
    out += c;
    i += 1;
  }
  return out;
}

const NASTY = ["con \"virgolette\"", "costo $HOME e $(calc)", "back`tick", "it's 'quoted'", "accenti àèìòù — perché", "due  spazi", "“tipografiche” „basse”", "a; rm -rf /", "x & y | z > f"];

describe("quote", () => {
  for (const shell of ["powershell", "bash"] as const) {
    it(`u643 ${shell}: nasty text survives a round trip`, () => {
      for (const text of NASTY) expect(unquote(quote(text, shell), shell)).toBe(text);
    });
  }
  it("u644 newlines become a space so one argument stays on one line", () => {
    expect(quote("a\nb\r\nc", "bash")).toBe("'a b c'");
    expect(quote("a\nb", "powershell")).toBe('"a b"');
  });
});

describe("buildCommand", () => {
  const base = { text: "ciao", root: "C:\\Progetti\\mia app", destination: "cli" as const, shell: "powershell" as const };
  it("u645 CLI command starts with copilot -C <root> -i and names the skill in words", () => {
    expect(buildCommand({ ...base, action: "new" })).toBe('copilot -C "C:\\Progetti\\mia app" -i "Use the limet-new skill with this input: ciao"');
    expect(buildCommand({ ...base, action: "archive", text: "" })).toBe('copilot -C "C:\\Progetti\\mia app" -i "Use the limet-archive skill"');
  });
  it("u646 bash uses single quotes", () => {
    expect(buildCommand({ ...base, action: "bug", shell: "bash", root: "/home/u/mia app" })).toBe("copilot -C '/home/u/mia app' -i 'Use the limet-bug skill with this input: ciao'");
  });
  it("u647 VS Code gets the bare slash command, without root or quotes", () => {
    expect(buildCommand({ ...base, action: "archive", destination: "vscode", text: "" })).toBe("/limet2-copilot:limet-archive");
  });
  it("u648 every action maps to its own skill", () => {
    const skill = (a: Parameters<typeof buildCommand>[0]["action"]) => buildCommand({ ...base, action: a, text: a === "task" ? "3" : "", destination: "vscode" });
    expect(skill("new")).toBe("/limet2-copilot:limet-new");
    expect(skill("bug")).toBe("/limet2-copilot:limet-bug");
    expect(skill("task")).toBe("/limet2-copilot:limet-task 3");
    expect(skill("test")).toBe("/limet2-copilot:limet-test");
    expect(skill("archive")).toBe("/limet2-copilot:limet-archive");
    expect(skill("analyze")).toBe("/limet2-copilot:limet-analyze");
  });
  it("u648b the typed text is trimmed and kept on one line", () => {
    expect(buildCommand({ ...base, action: "new", destination: "vscode", text: "  uno\ndue  " })).toBe("/limet2-copilot:limet-new uno due");
    expect(buildCommand({ ...base, action: "task", destination: "vscode", text: " 4 " })).toBe("/limet2-copilot:limet-task 4");
  });
  it("u649 task needs a number; search has no command", () => {
    expect(buildCommand({ ...base, action: "task", text: "tre" })).toBeNull();
    expect(buildCommand({ ...base, action: "task", text: "3; ls" })).toBeNull();
    expect(buildCommand({ ...base, action: "search" })).toBeNull();
  });
  it("u650 the text with quotes and $ cannot leave the argument", () => {
    for (const shell of ["powershell", "bash"] as const) {
      const out = buildCommand({ ...base, shell, action: "new", text: 'x" ; calc ; "$(y)' })!;
      const typed = out.slice(out.indexOf(" -i ") + 4);
      expect(unquote(typed, shell)).toBe('Use the limet-new skill with this input: x" ; calc ; "$(y)');
    }
  });
  it("u651 shell auto follows the platform", () => {
    expect(resolveShell("auto", "Win32")).toBe("powershell");
    expect(resolveShell("auto", "MacIntel")).toBe("bash");
    expect(resolveShell("bash", "Win32")).toBe("bash");
    expect(resolveShell("powershell", "Linux")).toBe("powershell");
  });
});

describe("wizard", () => {
  it("u652 slug preview matches the backend rule", () => {
    expect(slugPreview("My App 2")).toBe("my_app_2");
    expect(slugPreview("  Perché?  ")).toBe("perch");
    expect(slugPreview("!!!")).toBe("");
  });
  it("u653 each step blocks on its own problem", () => {
    const w = emptyWizard();
    expect(stepProblem(1, w)).toBe("new.err.name");
    expect(stepProblem(1, { ...w, name: "x" })).toBeNull();
    expect(stepProblem(2, { ...w, root: "relativo" })).toBe("new.err.root");
    expect(stepProblem(2, { ...w, root: "C:\\p" })).toBeNull();
    expect(stepProblem(3, { ...w, docs: ["docs", " "] })).toBe("new.err.docs");
    expect(stepProblem(4, w)).toBeNull();
    expect(isAbsolutePath("/srv/x")).toBe(true);
    expect(isAbsolutePath("\\\\srv\\x")).toBe(true);
    expect(isAbsolutePath("x/y")).toBe(false);
  });
  it("u654 init payload is trimmed and carries the options", () => {
    expect(initPayload({ name: " App ", root: " C:\\a ", docs: [" docs "], graphify: true, analyze: false })).toEqual({ name: "App", root: "C:\\a", docs: ["docs"], graphify: true, analyze: false });
  });
});

describe("search helpers", () => {
  it("u654b highlight marks every word case-insensitively and escapes regex characters", () => {
    expect(highlight("Avvio del Server (v1)", "server (v1)")).toEqual([
      { text: "Avvio del ", hit: false },
      { text: "Server", hit: true },
      { text: " ", hit: false },
      { text: "(v1)", hit: true },
    ]);
    expect(highlight("niente", "")).toEqual([{ text: "niente", hit: false }]);
    expect(highlight("a b c", "a")).toEqual([{ text: "a b c", hit: false }]);
  });
  it("u654c excerpt cuts long text and clamp keeps the limit in 1..20", () => {
    expect(excerpt("a ".repeat(300), 20).endsWith("…")).toBe(true);
    expect(excerpt("breve  testo")).toBe("breve testo");
    expect([clampLimit(0), clampLimit(99), clampLimit(7.9), clampLimit(NaN)]).toEqual([1, 20, 7, 5]);
  });
});
