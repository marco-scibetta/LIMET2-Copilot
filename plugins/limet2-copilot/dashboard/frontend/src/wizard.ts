export interface Wizard {
  name: string;
  root: string;
  docs: string[];
  graphify: boolean;
  analyze: boolean;
}

export const STEPS = 5;

export const emptyWizard = (): Wizard => ({ name: "", root: "", docs: ["docs"], graphify: false, analyze: false });

/** Same rule as the backend registry: lowercase, runs of other characters become "_". */
export function slugPreview(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
}

export function isAbsolutePath(path: string): boolean {
  return /^[A-Za-z]:[\\/]/.test(path) || path.startsWith("\\\\") || path.startsWith("/");
}

/** Returns the message key of the problem that blocks the step, or null when it can be left. */
export function stepProblem(step: number, w: Wizard): string | null {
  if (step === 1 && slugPreview(w.name) === "") return "new.err.name";
  if (step === 2 && !isAbsolutePath(w.root.trim())) return "new.err.root";
  if (step === 3 && w.docs.some((d) => d.trim() === "")) return "new.err.docs";
  return null;
}

export function initPayload(w: Wizard) {
  return {
    name: w.name.trim(),
    root: w.root.trim(),
    docs: w.docs.map((d) => d.trim()),
    graphify: w.graphify,
    analyze: w.analyze,
  };
}
