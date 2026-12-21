import { describe, expect, it } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { canCancelPlayground, canRunLifecycle, lifecyclePayload, type PlaygroundView } from "./playground";
import { localizeExercise, type PlaygroundExercise } from "./playground";
import { DICTIONARIES, translate } from "./i18n";
import { Exercise, ExercisePicker, PlaygroundContent, exerciseForSelection, exercisesForProject } from "./views/Playground";

const base: PlaygroundView = {
  state: "not_initialized",
  phase: null,
  error: null,
  target: "/tmp/playground",
  ports: { qdrant: 6434, dashboard: 8788 },
  manifest: null,
  projects: [],
  exercises: [],
  catalog_version: "0009.1",
  job: null,
  actions_enabled: true,
};

describe("playground SPA helpers", () => {
  it("u979 lifecycle actions follow state and main-dashboard boundary", () => {
    expect(canRunLifecycle(base, "init")).toBe(true);
    expect(canRunLifecycle(base, "reset")).toBe(false);
    expect(canRunLifecycle({ ...base, state: "ready" }, "reset")).toBe(true);
    expect(canRunLifecycle({ ...base, state: "ready" }, "remove")).toBe(true);
    expect(canRunLifecycle({ ...base, state: "ready", actions_enabled: false }, "reset")).toBe(false);
    expect(canRunLifecycle({ ...base, state: "ready", job: { id: "j", stato: "in corso" } }, "remove")).toBe(false);
  });

  it("u977 init consent is separate from destructive confirmation", () => {
    expect(lifecyclePayload("init", false)).toEqual({ confirm_model_download: false });
    expect(lifecyclePayload("init", true)).toEqual({ confirm_model_download: true });
    expect(lifecyclePayload("reset", false)).toEqual({ confirmed: true });
    expect(lifecyclePayload("remove", true)).toEqual({ confirmed: true });
  });

  it("u978 cancel is unavailable after the mutating phase", () => {
    expect(canCancelPlayground(null)).toBe(false);
    expect(canCancelPlayground({ id: "j", stato: "in corso", fase: "preparing" })).toBe(true);
    expect(canCancelPlayground({ id: "j", stato: "in corso", fase: "mutating" })).toBe(false);
    expect(canCancelPlayground({ id: "j", stato: "ok", fase: "completed" })).toBe(false);
  });

  it("u988 renders all exercises as visible choices and resolves the selected detail", () => {
    const exercises: PlaygroundExercise[] = Array.from({ length: 6 }, (_, index) => ({
      id: `PG-0${index + 1}`,
      title: `Esercizio ${index + 1}`,
      summary: "Sintesi",
      projects: index === 1 || index === 3 || index === 4 ? ["pg_shop"] : ["pg_shop", "pg_lib"],
      requirements: ["RF-52"],
      prerequisites: [],
      steps: [],
      expected: { summary: "Atteso", example: "ok" },
      verify: [],
      restore: [],
      common_errors: [],
      estimated_minutes: 1,
    }));
    const html = renderToStaticMarkup(createElement(ExercisePicker, {
      exercises,
      selected: "PG-04",
      onSelect: () => undefined,
      label: "Esercizi disponibili",
    }));
    expect([...html.matchAll(/exercise-choice/g)]).toHaveLength(6);
    for (const exercise of exercises) expect(html).toContain(exercise.id);
    expect(html).toContain('aria-pressed="true"');
    expect(exerciseForSelection(exercises, "PG-04")?.id).toBe("PG-04");
    expect(exerciseForSelection(exercises, "missing")?.id).toBe("PG-01");
    expect(exercisesForProject(exercises, "pg_shop")).toHaveLength(6);
    expect(exercisesForProject(exercises, "pg_lib").map((item) => item.id)).toEqual(["PG-01", "PG-03", "PG-06"]);
    expect(exercisesForProject(exercises, "normal_project")).toHaveLength(6);

    const detail = renderToStaticMarkup(createElement(Exercise, {
      exercise: { ...exercises[0], prerequisites: ["Indice pronto."] },
      shell: "powershell",
      t: (key) => DICTIONARIES.it[key],
      alert: () => undefined,
    }));
    expect(detail).toContain("Prerequisiti");
    expect(detail).toContain("Indice pronto.");
    expect(detail).toContain("Requisiti");
    expect(detail).toContain("RF-52");

    const localized = exercises.map((exercise, index) => ({
      ...exercise,
      summary: `Sintesi ${index + 1}`,
      prerequisites: [`Prerequisito ${index + 1}`],
      steps: [{ action: `Azione ${index + 1}`, commands: { powershell: `cmd-ps-${index + 1}`, bash: `cmd-sh-${index + 1}` } }],
      expected: { summary: `Atteso ${index + 1}`, example: `output-${index + 1}` },
      verify: [`Verifica ${index + 1}`],
      restore: [`Ripristina ${index + 1}`],
      common_errors: [{ symptom: `Errore ${index + 1}`, remedy: `Rimedio ${index + 1}` }],
      i18n: {
        en: {
          title: `Exercise ${index + 1}`,
          summary: `Summary ${index + 1}`,
          prerequisites: [`Prerequisite ${index + 1}`],
          steps: [`Run step ${index + 1}`],
          expected: { summary: `Expected ${index + 1}`, example: `output-${index + 1}` },
          verify: [`Verify ${index + 1}`],
          restore: [`Restore ${index + 1}`],
          common_errors: [{ symptom: `Error ${index + 1}`, remedy: `Remedy ${index + 1}` }],
        },
      },
    }));
    const wired = renderToStaticMarkup(createElement(PlaygroundContent, {
      view: { ...base, exercises: localized },
      project: { slug: "pg_lib", nome: "PG Lib" },
      lang: "en",
      selected: "PG-03",
      shell: "powershell",
      modelDownload: false,
      busy: false,
      log: "",
      t: (key, vars) => translate("en", key, vars),
      alert: () => undefined,
      onSelect: () => undefined,
      onModelDownload: () => undefined,
      onAction: () => undefined,
      onCancel: () => undefined,
    }));
    expect(wired).toContain("3 of 6 for PG Lib");
    expect([...wired.matchAll(/class="exercise-choice"/g)]).toHaveLength(3);
    expect(wired).toContain("PG-01");
    expect(wired).not.toContain("PG-02");
    expect(wired).toContain("PG-03");
    expect(wired).not.toContain("PG-04");
    expect(wired).not.toContain("PG-05");
    expect(wired).toContain("PG-06");
    expect(wired).toContain('aria-pressed="true"');
    expect(wired).toContain("Exercise 3");
    expect(wired).toContain("Prerequisite 3");
    expect(wired).toContain("RF-52");
    expect(wired).toContain("Run step 3");
    expect(wired).toContain("cmd-ps-3");
    expect(wired).toContain("Expected 3");
    expect(wired).toContain("Verify 3");
    expect(wired).toContain("Restore 3");
    expect(wired).toContain("Error 3");
    expect(wired).toContain("Remedy 3");
  });

  it("u989 localizes exercise copy while preserving commands and project scope", () => {
    const exercise: PlaygroundExercise = {
      id: "PG-02",
      title: "Indicizza e ispeziona PG Shop",
      summary: "Crea l'indice.",
      projects: ["pg_shop"],
      requirements: ["RF-52"],
      prerequisites: ["Indice pronto."],
      steps: [{ action: "Indicizza il progetto.", commands: { powershell: "ps", bash: "bash" } }],
      expected: { summary: "Tre chunk.", example: "3" },
      verify: ["Conta tre chunk."],
      restore: ["Reset."],
      common_errors: [{ symptom: "Ollama fermo.", remedy: "Avvialo." }],
      estimated_minutes: 10,
      i18n: {
        en: {
          title: "Index and inspect PG Shop",
          summary: "Create the index.",
          prerequisites: ["Index ready."],
          steps: ["Index the project."],
          expected: { summary: "Three chunks.", example: "3" },
          verify: ["Count three chunks."],
          restore: ["Reset."],
          common_errors: [{ symptom: "Ollama stopped.", remedy: "Start it." }],
        },
      },
    };
    const localized = localizeExercise(exercise, "en");
    expect(localized.title).toBe("Index and inspect PG Shop");
    expect(localized.steps[0].action).toBe("Index the project.");
    expect(localized.steps[0].commands).toEqual({ powershell: "ps", bash: "bash" });
    expect(localized.projects).toEqual(["pg_shop"]);
  });
});
