import { useCallback, useEffect, useRef, useState } from "react";
import { useApp } from "../context";
import type { Job } from "../ops";
import { isActive, visibleLog } from "../ops";
import { canCancelPlayground, lifecyclePayload, localizeExercise, canRunLifecycle, type PlaygroundExercise, type PlaygroundView } from "../playground";

export function exerciseForSelection(exercises: PlaygroundExercise[], selected: string): PlaygroundExercise | null {
  return exercises.find((item) => item.id === selected) ?? exercises[0] ?? null;
}

export function exercisesForProject(exercises: PlaygroundExercise[], project: string): PlaygroundExercise[] {
  if (!project) return exercises;
  const matching = exercises.filter((exercise) => exercise.projects.includes(project));
  return matching.length ? matching : exercises;
}

export function ExercisePicker({
  exercises,
  selected,
  onSelect,
  label,
}: {
  exercises: PlaygroundExercise[];
  selected: string;
  onSelect: (id: string) => void;
  label: string;
}) {
  return (
    <div className="exercise-picker" role="group" aria-label={label}>
      {exercises.map((exercise) => (
        <button
          key={exercise.id}
          type="button"
          className="exercise-choice"
          aria-pressed={selected === exercise.id}
          onClick={() => onSelect(exercise.id)}
        >
          <strong>{exercise.id}</strong>
          <span>{exercise.title}</span>
          <small>{exercise.estimated_minutes} min</small>
        </button>
      ))}
    </div>
  );
}

export function Exercise({
  exercise,
  shell,
  t,
  alert,
}: {
  exercise: PlaygroundExercise;
  shell: "powershell" | "bash";
  t: ReturnType<typeof useApp>["t"];
  alert: ReturnType<typeof useApp>["alert"];
}) {
  return (
    <section className="exercise-detail">
      <h3>{exercise.id} — {exercise.title}</h3>
      <p>{exercise.summary}</p>
      <p className="muted">{exercise.estimated_minutes} min</p>
      <h4>{t("playground.exercises.prerequisites")}</h4>
      <ul>{exercise.prerequisites.map((item) => <li key={item}>{item}</li>)}</ul>
      <h4>{t("playground.exercises.requirements")}</h4>
      <p>{exercise.requirements.join(", ")}</p>
      <h4>{t("playground.exercises.steps")}</h4>
      <ol>
        {exercise.steps.map((step, index) => (
          <li key={`${exercise.id}:${index}`}>
            <p>{step.action}</p>
            {step.commands && (
              <div className="code"><button type="button" className="copy" onClick={() => navigator.clipboard.writeText(step.commands![shell]).then(() => alert("info", t("copied")))}>{t("playground.copy")}</button><pre><code>{step.commands[shell]}</code></pre></div>
            )}
            {step.copilot && <pre className="mono">{step.copilot}</pre>}
            {step.dashboard_path && <code>{step.dashboard_path}</code>}
          </li>
        ))}
      </ol>
      <h4>{t("playground.exercises.verify")}</h4>
      <p>{exercise.expected.summary}</p>
      <pre className="mono">{exercise.expected.example}</pre>
      <ul>{exercise.verify.map((item) => <li key={item}>{item}</li>)}</ul>
      <details><summary>{t("playground.exercises.restore")}</summary><ul>{exercise.restore.map((item) => <li key={item}>{item}</li>)}</ul></details>
      <details><summary>{t("playground.exercises.errors")}</summary><ul>{exercise.common_errors.map((item) => <li key={item.symptom}><strong>{item.symptom}</strong> — {item.remedy}</li>)}</ul></details>
    </section>
  );
}

export function PlaygroundContent({
  view,
  project,
  lang,
  selected,
  shell,
  modelDownload,
  busy,
  log,
  t,
  alert,
  onSelect,
  onModelDownload,
  onAction,
  onCancel,
}: {
  view: PlaygroundView;
  project: { slug: string; nome: string } | null;
  lang: "it" | "en";
  selected: string;
  shell: "powershell" | "bash";
  modelDownload: boolean;
  busy: boolean;
  log: string;
  t: ReturnType<typeof useApp>["t"];
  alert: ReturnType<typeof useApp>["alert"];
  onSelect: (id: string) => void;
  onModelDownload: (value: boolean) => void;
  onAction: (kind: "init" | "reset" | "remove") => void;
  onCancel: () => void;
}) {
  const exercises = exercisesForProject(
    view.exercises.map((item) => localizeExercise(item, lang)),
    project?.slug ?? "",
  );
  const exercise = exerciseForSelection(exercises, selected);
  const active = view.job ?? null;
  const primaryShell = shell === "powershell" ? "powershell" : "bash";
  return (
    <section className="page-stack">
      <div className="card">
        <h2>Playground</h2>
        <p>{t("playground.intro")}</p>
        <h3>{t("playground.exercises")} · {t("playground.exercises.scope", {
          project: project?.nome ?? "",
          n: exercises.length,
          total: view.exercises.length,
        })}</h3>
        <ExercisePicker
          exercises={exercises}
          selected={exercise?.id ?? ""}
          onSelect={onSelect}
          label={t("playground.exercises.pick")}
        />
      </div>
      <div className="card">
        {exercise ? <Exercise exercise={exercise} shell={primaryShell} t={t} alert={alert} /> : <p className="muted">{t("playground.exercises.pick")}</p>}
      </div>
      <div className="card">
        <h3>{t("playground.state")}</h3>
        <dl className="playground-state">
          <dt>{t("playground.state")}</dt><dd>{view.state}{view.phase ? ` · ${view.phase}` : ""}</dd>
          <dt>{t("playground.target")}</dt><dd className="mono">{view.target}</dd>
          <dt>{t("playground.qdrant")}</dt><dd>127.0.0.1:{view.ports.qdrant}</dd>
          <dt>{t("playground.dashboard")}</dt><dd>127.0.0.1:{view.ports.dashboard}</dd>
        </dl>
        {view.error && <p className="error">{view.error}</p>}
        {!view.actions_enabled && <p className="muted">{t("playground.actions.disabled")}</p>}
        <label className="checkbox"><input type="checkbox" checked={modelDownload} onChange={(event) => onModelDownload(event.target.checked)} /> {t("playground.model")}</label>
        <div className="quick">
          <button disabled={busy || !canRunLifecycle(view, "init")} onClick={() => onAction("init")}>{t("playground.init")}</button>
          <button disabled={busy || !canRunLifecycle(view, "reset")} onClick={() => onAction("reset")}>{t("playground.reset")}</button>
          <button className="danger" disabled={busy || !canRunLifecycle(view, "remove")} onClick={() => onAction("remove")}>{t("playground.remove")}</button>
        </div>
      </div>
      <div className="two-col">
        <div className="card">
          <h3>{t("playground.job")}</h3>
          {active ? (
            <>
              <p><strong>{active.tipo}</strong> — {active.stato}{active.fase ? ` · ${active.fase}` : ""}</p>
              <button disabled={!canCancelPlayground(active)} onClick={onCancel}>{t("ops.job.cancel")}</button>
              <pre className="mono joblog" aria-live="polite">{visibleLog(log) || t("ops.job.nolog")}</pre>
            </>
          ) : <p className="muted">{t("playground.nojob")}</p>}
        </div>
        <div className="card">
          <h3>{t("playground.projects")}</h3>
          <ul>{view.projects.map((item) => <li key={item.slug}><strong>{item.slug}</strong> — {item.name}<div className="muted mono">{item.root}</div><div className="muted">{item.docs.join(", ")} · {item.linked.join(", ")}</div></li>)}</ul>
        </div>
      </div>
    </section>
  );
}

export default function Playground() {
  const { client, t, alert, shell, project, lang } = useApp();
  const [view, setView] = useState<PlaygroundView | null>(null);
  const [selected, setSelected] = useState("");
  const [modelDownload, setModelDownload] = useState(false);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState("");
  const offset = useRef(0);

  const load = useCallback(async () => {
    try {
      const next = await client.get<PlaygroundView>("/api/playground");
      setView(next);
      setSelected((current) => next.exercises.some((item) => item.id === current) ? current : next.exercises[0]?.id ?? "");
    } catch (error) {
      alert("error", (error as Error).message, (error as { failure?: { rimedio?: string } }).failure?.rimedio);
    }
  }, [client, alert]);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), 3000);
    return () => window.clearInterval(timer);
  }, [load]);

  const active = view?.job ?? null;
  useEffect(() => {
    setLog("");
    offset.current = 0;
    if (!active) return;
    let stop = false;
    const tick = async () => {
      try {
        const part = await client.get<{ testo: string; offset: number }>(`/api/jobs/${encodeURIComponent(active.id)}/log?offset=${offset.current}`);
        offset.current = part.offset;
        if (part.testo) setLog((previous) => previous + part.testo);
      } catch { /* the next status poll recovers */ }
      if (!stop && isActive(active)) window.setTimeout(() => void tick(), 1500);
    };
    void tick();
    return () => { stop = true; };
  }, [client, active?.id]);

  const action = async (kind: "init" | "reset" | "remove") => {
    if (!view || !canRunLifecycle(view, kind)) return;
    if (kind === "init" && !modelDownload) {
      alert("warning", t("playground.model"));
      return;
    }
    if (kind === "reset" && !window.confirm(t("playground.confirm.reset"))) return;
    if (kind === "remove" && !window.confirm(t("playground.confirm.remove"))) return;
    setBusy(true);
    try {
      await client.post<{ job: Job }>(`/api/playground/${kind}`, lifecyclePayload(kind, modelDownload));
      await load();
    } catch (error) {
      alert("error", (error as Error).message, (error as { failure?: { rimedio?: string } }).failure?.rimedio);
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!active || !canCancelPlayground(active)) return;
    try {
      await client.post(`/api/jobs/${encodeURIComponent(active.id)}/cancel`, {});
      await load();
    } catch (error) {
      alert("error", (error as Error).message, (error as { failure?: { rimedio?: string } }).failure?.rimedio);
    }
  };

  if (!view) return <div className="card"><p className="muted">{t("doc.loading")}</p></div>;
  return (
    <PlaygroundContent
      view={view}
      project={project ? { slug: project.slug, nome: project.nome } : null}
      lang={lang}
      selected={selected}
      shell={shell}
      modelDownload={modelDownload}
      busy={busy}
      log={log}
      t={t}
      alert={alert}
      onSelect={setSelected}
      onModelDownload={setModelDownload}
      onAction={(kind) => void action(kind)}
      onCancel={() => void cancel()}
    />
  );
}
