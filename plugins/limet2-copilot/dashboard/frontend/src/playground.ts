import type { Job } from "./ops";

export type PlaygroundState =
  | "not_initialized"
  | "initializing"
  | "ready"
  | "resetting"
  | "removing"
  | "error";

export interface PlaygroundManifest {
  id: string;
  state: Exclude<PlaygroundState, "not_initialized" | "error">;
  phase: string | null;
  generation: number;
  plugin_version: string;
  initialized_at: string;
  last_reset_at: string | null;
  qdrant: { url: string; port: number };
  dashboard: { port: number };
}

export interface PlaygroundExercise {
  id: string;
  title: string;
  summary: string;
  projects: string[];
  requirements: string[];
  i18n?: {
    en?: {
      title: string;
      summary: string;
      prerequisites: string[];
      steps: string[];
      expected: { summary: string; example: string };
      verify: string[];
      restore: string[];
      common_errors: { symptom: string; remedy: string }[];
    };
  };
  prerequisites: string[];
  steps: {
    action: string;
    copilot?: string;
    dashboard_path?: string;
    commands?: { powershell: string; bash: string };
  }[];
  expected: { summary: string; example: string };
  verify: string[];
  restore: string[];
  common_errors: { symptom: string; remedy: string }[];
  estimated_minutes: number;
}

export function localizeExercise(exercise: PlaygroundExercise, language: "it" | "en"): PlaygroundExercise {
  if (language === "it") return exercise;
  const translated = exercise.i18n?.en;
  if (!translated) return exercise;
  return {
    ...exercise,
    ...translated,
    steps: exercise.steps.map((step, index) => ({
      ...step,
      action: translated.steps[index] ?? step.action,
    })),
  };
}

export interface PlaygroundView {
  state: PlaygroundState;
  phase: string | null;
  error: string | null;
  target: string;
  ports: { qdrant: number; dashboard: number };
  manifest: PlaygroundManifest | null;
  projects: { slug: string; name: string; root: string; docs: string[]; linked: string[] }[];
  exercises: PlaygroundExercise[];
  catalog_version: string;
  job: Job | null;
  actions_enabled: boolean;
}

export function lifecyclePayload(
  action: "init" | "reset" | "remove",
  modelDownload: boolean,
) {
  if (action === "init") return { confirm_model_download: modelDownload };
  return { confirmed: true };
}

export function canRunLifecycle(view: PlaygroundView, action: "init" | "reset" | "remove"): boolean {
  if (!view.actions_enabled || view.job?.stato === "in corso" || view.job?.stato === "in coda") return false;
  if (action === "init") return view.state === "not_initialized" || view.state === "initializing";
  if (action === "reset") return view.state === "ready" || view.state === "resetting";
  return view.state !== "not_initialized";
}

export function canCancelPlayground(job: Job | null): boolean {
  return !!job && ["in coda", "in corso"].includes(job.stato) && job.fase !== "mutating";
}
