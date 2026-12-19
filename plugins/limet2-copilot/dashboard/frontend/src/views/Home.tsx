import { useCallback, useEffect, useMemo, useState } from "react";
import { type Cycle, type SessionsAnswer, percent, progressLabel, resumeCommand, orderCycles, sessionsVisible, type DoctorReport } from "../artifacts";
import { ACTIONS, buildCommand, type Action, type Destination } from "../commands";
import { useApp } from "../context";
import { jobLevel, jobPercent, type Job } from "../ops";
import { ago, nextStep, projectJobs, tiles, type Ago } from "../overview";
import { Results, runSearch } from "./Search";

type Answer = Awaited<ReturnType<typeof runSearch>>;

export default function Home() {
  const { t, client, project, general, alert, shell } = useApp();
  const slug = project?.slug;
  const [cycles, setCycles] = useState<Cycle[] | null>(null);
  const [sessions, setSessions] = useState<SessionsAnswer | null>(null);
  const [report, setReport] = useState<DoctorReport | null | undefined>(undefined);
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    let live = true;
    setCycles(null); setSessions(null);
    if (!slug) return;
    const q = `?project=${encodeURIComponent(slug)}`;
    client.get<{ cicli: Cycle[] }>(`/api/artifacts${q}`).then((b) => live && setCycles(b.cicli), () => live && setCycles(null));
    client.get<SessionsAnswer>(`/api/sessions${q}`).then((a) => live && setSessions(a), () => live && setSessions(null));
    return () => { live = false; };
  }, [client, slug]);

  useEffect(() => {
    let live = true;
    const pull = () => {
      setNow(Date.now());
      client.get<DoctorReport>(`/api/doctor${slug ? `?project=${encodeURIComponent(slug)}` : ""}`).then((r) => live && setReport(r), () => live && setReport(null));
      client.get<{ job: Job[] }>("/api/jobs").then((b) => live && setJobs(b.job), () => live && setJobs(null));
    };
    pull();
    const timer = window.setInterval(pull, 10000);
    return () => { live = false; window.clearInterval(timer); };
  }, [client, slug]);

  const agoText = useCallback((a: Ago) => t(`home.ago.${a.unit}` as "home.ago.min", { n: a.n }), [t]);

  if (!project) return <Guide />;

  const q = `?progetto=${encodeURIComponent(project.slug)}`;
  const cards = tiles({ slug: project.slug, chunks: project.chunk, report: report ?? null, jobs, cycles, now });
  const checking = (key: string) => report === undefined && (key === "qdrant" || key === "ollama");
  const active = orderCycles(cycles ?? []).filter((c) => c.stato === "attivo");
  const recent = jobs ? projectJobs(jobs, project.slug) : null;
  const level = (l: string) => t(`home.level.${l}` as "home.level.ok");

  return (
    <section className="home">
      <h2 className="home-title">{project.nome}</h2>
      <div className="tiles">
        {cards.map((c) => (
          <a key={c.key} className={`tile ${c.level}`} href={`${c.href}${q}`}>
            <span className="tile-label">{t(`home.tile.${c.key}` as "home.tile.chunks")}</span>
            <span className="tile-value">{checking(c.key) ? "—" : c.ago ? agoText(c.ago) : c.value || level(c.level)}</span>
            <span className="tile-state"><span className={`dot ${c.level}`} aria-hidden="true" />{checking(c.key) ? t("int.loading") : c.key === "cycle" ? t(c.level === "ok" ? "home.level.active" : "home.level.none") : level(c.level)}</span>
          </a>
        ))}
      </div>
      <div className="home-grid">
        <Suggester key={project.slug} />
        <div className="home-side">
          <div className="card">
            <h3>{t("home.cycle.title")}</h3>
            {cycles === null ? <p className="muted">—</p> : active.length === 0 ? <p className="muted">{t("home.cycle.none")}</p> : (
              <ul className="plain">{active.map((c) => {
                const pct = percent(c.avanzamento);
                const next = nextStep(c);
                return (
                  <li key={c.id}>
                    <a href={`#/artefatti${q}`}>{c.id}</a> <span className="muted">{progressLabel(c.avanzamento)}</span>
                    {pct !== null && <progress value={pct} max={100} aria-label={`${c.id} ${pct}%`} />}
                    <div className="muted">{next ? t("home.cycle.next", { doc: next }) : t("home.cycle.complete")}</div>
                  </li>
                );
              })}</ul>
            )}
          </div>
          <div className="card">
            <h3>{t("home.jobs.title")}</h3>
            {recent === null ? <p className="muted">—</p> : recent.length === 0 ? <p className="muted">{t("home.jobs.none")}</p> : (
              <ul className="plain">{recent.map((j) => {
                const when = ago(j.fine ?? j.inizio, now);
                const pct = jobPercent(j);
                return (
                  <li key={j.id}>
                    <a href={`#/altro/job${q}&job=${encodeURIComponent(j.id)}`}>
                      <span className={`dot ${jobLevel(j.stato)}`} aria-hidden="true" /> {j.tipo} — {j.stato}{pct !== null ? ` ${pct}%` : ""}
                    </a>
                    {when && <span className="muted"> · {agoText(when)}</span>}
                  </li>
                );
              })}</ul>
            )}
            <a href={`#/altro/job${q}`}>{t("home.jobs.all")}</a>
          </div>
          {sessionsVisible(sessions) && (
            <div className="card">
              <h3>{t("ctx.sessions")}</h3>
              <ul className="plain">{sessions!.sessioni.map((s) => {
                const command = resumeCommand(project.root, s.resumeId, shell);
                return (
                  <li key={s.resumeId}>{s.name || s.resumeId.slice(0, 8)} <span className="muted">{s.branch ?? ""}</span>{" "}
                    <button onClick={() => navigator.clipboard?.writeText(command).then(() => alert("info", t("copied")), () => alert("warning", command))}>{t("ctx.resume")}</button></li>
                );
              })}</ul>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function Guide() {
  const { t, navigate } = useApp();
  const steps = useMemo(() => [1, 2, 3] as const, []);
  return (
    <section className="home">
      <div className="card guide">
        <h2>{t("home.guide.title")}</h2>
        <ol>
          {steps.map((n) => (
            <li key={n}>
              <strong>{t(`home.guide.${n}` as "home.guide.1")}</strong>
              <span className="muted">{t(`home.guide.${n}d` as "home.guide.1d")}</span>
            </li>
          ))}
        </ol>
        <button className="primary" onClick={() => navigate(["nuovo"])}>+ {t("project.add")}</button>
      </div>
    </section>
  );
}

function Suggester() {
  const { t, client, project, setCommand, alert, route, shell } = useApp();
  const [action, setAction] = useState<Action>((route.params.azione as Action) || "new");
  const [destination, setDestination] = useState<Destination>("cli");
  const [text, setText] = useState("");
  const [prepared, setPrepared] = useState<string | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [asked, setAsked] = useState("");

  useEffect(() => { setPrepared(null); setAnswer(null); setCommand(""); }, [action, destination, text, project, setCommand]);

  const prepare = async () => {
    if (!project) return;
    if (action === "search") {
      try { setAnswer(await runSearch(client, { query: text, project: project.slug, limite: 5, collegati: true, ambito: "knowledge" })); setAsked(text); }
      catch { setAnswer(null); }
      return;
    }
    const built = buildCommand({ action, text, root: project.root, destination, shell });
    if (built === null) { alert("warning", t("home.task.hint")); return; }
    setPrepared(built);
    setCommand(built);
  };
  const copy = () => prepared && navigator.clipboard?.writeText(prepared).then(() => alert("info", t("copied")), () => alert("warning", prepared));

  return (
    <div className="card home-main">
      <h3>{t("home.cmd.title")}</h3>
      <div className="quick" role="group" aria-label={t("home.action")}>
        {ACTIONS.map((a) => <button key={a} type="button" aria-pressed={action === a} className={action === a ? "primary" : ""} onClick={() => setAction(a)}>{t(`action.${a}` as const)}</button>)}
      </div>
      <form className="suggest-row" onSubmit={(e) => { e.preventDefault(); void prepare(); }}>
        <textarea rows={4} value={text} placeholder={t("home.cmd.placeholder")} aria-label={t("home.text")} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void prepare(); } }} />
        {action !== "search" && (
          <select value={destination} aria-label={t("home.dest")} onChange={(e) => setDestination(e.target.value as Destination)}>
            <option value="cli">{t("home.dest.cli")}</option><option value="vscode">{t("home.dest.vscode")}</option>
          </select>
        )}
        <button className="primary">{t("home.prepare")}</button>
      </form>
      {action === "task" && <p className="muted">{t("home.task.hint")}</p>}
      {prepared !== null && (
        <div className="preview">
          <pre className="mono" data-testid="comando">{prepared}</pre>
          <button className="primary" onClick={copy}>{t("home.copy")}</button>
          <p className="muted">{t("home.note")}</p>
        </div>
      )}
      {answer && <Results answer={answer} query={asked} />}
    </div>
  );
}
