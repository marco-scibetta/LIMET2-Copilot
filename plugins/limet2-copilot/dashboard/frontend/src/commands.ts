export type Shell = "powershell" | "bash";
export type Destination = "cli" | "vscode";
export type Action = "new" | "bug" | "task" | "test" | "archive" | "analyze" | "search";

export const SKILLS: Record<Exclude<Action, "search">, string> = {
  new: "limet-new",
  bug: "limet-bug",
  task: "limet-task",
  test: "limet-test",
  archive: "limet-archive",
  analyze: "limet-analyze",
};

export const ACTIONS: Action[] = ["new", "bug", "task", "test", "archive", "analyze", "search"];

export function resolveShell(setting: string, platform: string): Shell {
  if (setting === "powershell" || setting === "bash") return setting;
  return /^win/i.test(platform) ? "powershell" : "bash";
}

const flatten = (value: string) => value.replace(/[\r\n]+/g, " ");

/** Quotes one argument so that the shell passes it through as plain text. */
export function quote(value: string, shell: Shell): string {
  const text = flatten(value);
  if (shell === "bash") return `'${text.replace(/'/g, `'\\''`)}'`;
  // PowerShell also reads typographic double quotes as string delimiters
  return `"${text.replace(/[`$"\u201c\u201d\u201e\u201f]/g, (c) => "`" + c)}"`;
}

export interface CommandInput {
  action: Action;
  text: string;
  root: string;
  destination: Destination;
  shell: Shell;
}

/** Returns the command to copy, or null when the action has none or the input is not valid. */
export function buildCommand(input: CommandInput): string | null {
  if (input.action === "search") return null;
  const text = flatten(input.text).trim();
  if (input.action === "task" && !/^\d+$/.test(text)) return null;
  const skill = SKILLS[input.action];
  if (input.destination === "vscode") return `/limet2-copilot:${skill}${text ? " " + text : ""}`;
  // copilot -i does not resolve slash commands at startup, so the CLI gets the skill by name
  const prompt = `Use the ${skill} skill${text ? " with this input: " + text : ""}`;
  return `copilot -C ${quote(input.root, input.shell)} -i ${quote(prompt, input.shell)}`;
}
