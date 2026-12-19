import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { type DoctorReport } from "../artifacts";
import { buildCommand } from "../commands";
import { useApp } from "../context";
import { checkAnchor } from "../docs";
import { HelpLink } from "./Docs";
import { activeJob, estimateMinutes, history, isActive, jobLevel, jobPercent, MODES, nextPoll, reindexBody, sectionOf, SECTIONS, visibleLog, type Job, type ReindexAnswer, type ReindexMode } from "../ops";

type Ctx = ReturnType<typeof useApp>;
const fail = (alert: Ctx["alert"]) => (e: unknown) => alert("error", (e as Error).message, (e as { failure?: { rimedio?: string } })?.failure?.rimedio);

function Reindex() {
  const { t, client, project, navigate, alert } = useApp();
  const [mode, setMode] = useState<ReindexMode>("incremental");
  const [all, setAll] = useState(false);
  const [pending, setPending] = useState<ReindexAnswer | null>(null);
  const [busy, setBusy] = useState(false);
  const target = all ? null : project?.slug ?? null;

  const run = (confirm: boolean) => {
    setBusy(true);
    client.post<ReindexAnswer>("/api/reindex", reindexBody(mode, target, confirm))
      .then((a) => {
        if (a.conferma_richiesta) { setPending(a); return; }
        setPending(null);
        a.rifiutati.forEach((r) => alert("warning", `${r.progetto}: ${r.errore}`, r.causa));
        if (a.avviati.length) { alert("info", t("ops.reindex.started")); navigate(["altro", "job"], { progetto: project?.slug ?? "", job: a.avviati[0].id }); }
      }, fail(alert))
      .finally(() => setBusy(false));
  };

  return (
    <div className="card">
      <h2>Re-index</h2>
      <label>{t("ops.mode")}{" "}
        <select value={mode} onChange={(e) => { setMode(e.target.value as ReindexMode); setPending(null); }}>
          {MODES.map((m) => <option key={m} value={m}>{t(`ops.mode.${m}` as "ops.mode.force")}</option>)}
        </select>
      </label>
      <p className="muted">{t(`ops.mode.${mode}.hint` as "ops.mode.force.hint")}</p>
      <label><input type="checkbox" checked={all} onChange={(e) => { setAll(e.target.checked); setPending(null); }} /> {t("ops.allProjects")}</label>
      <div className="quick"><button disabled={busy || (!all && !project)} onClick={() => run(false)}>{t("ops.reindex.start")}</button></div>
      {pending && (
        <div className="card" role="alertdialog" aria-label={t("ops.confirm.title")}>
          <h3>{t("ops.confirm.title")}</h3>
          <ul>{pending.stime.map((s) => {
            const m = estimateMinutes(s);
            return <li key={s.progetto}>{s.progetto}: {s.chunk} chunk · {m === null ? t("ops.estimate.unknown") : t("ops.estimate.minutes", { n: m })}{s.serve_conferma ? " ⚠" : ""}</li>;
          })}</ul>
          <div className="quick">
            <button disabled={busy} onClick={() => run(true)}>{t("ops.confirm.go")}</button>
            <button onClick={() => setPending(null)}>{t("ops.confirm.cancel")}</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Analyze() {
  const { t, project, shell, alert, navigate } = useApp();
  if (!project) return <p className="muted">{t("ops.noProject")}</p>;
  const command = buildCommand({ action: "analyze", text: "", root: project.root, destination: "cli", shell }) ?? "";
  return (
    <div className="card">
      <h2>{t("ops.analyze")}</h2>
      <p>{project.analyze ? t("ops.analyze.on") : t("ops.analyze.off")}</p>
      <p className="muted">{t("ops.analyze.hint")}</p>
      <pre className="mono">{command}</pre>
      <div className="quick">
        <button onClick={() => navigator.clipboard?.writeText(command).then(() => alert("info", t("copied")), () => alert("warning", command))}>{t("ops.copy")}</button>
        <button onClick={() => navigate(["impostazioni", "repository"], { progetto: project.slug })}>{t("int.settings")}</button>
      </div>
    </div>
  );
}

function Diagnostics() {
  const { t, client, project, alert, lang } = useApp();
  const [report, setReport] = useState<DoctorReport | null>(null);
  const slug = project?.slug;
  const load = useCallback(() => client.get<DoctorReport>(`/api/doctor?lang=${lang}${slug ? `&project=${encodeURIComponent(slug)}` : ""}`).then(setReport, fail(alert)), [client, slug, alert, lang]);
  useEffect(() => { void load(); }, [load]);
  return (
    <div className="card">
      <h2>{t("ops.doctor")} <button onClick={() => void load()}>{t("ops.doctor.rerun")}</button></h2>
      <ul>{(report?.checks ?? []).map((c) => (
        <li key={c.id}><span className={`dot ${c.status}`} aria-hidden="true" /> <strong>{c.title}</strong> <HelpLink page="risoluzione-problemi" anchor={checkAnchor(c.id)} /> [{c.status}] — {c.cause}
          {c.status !== "ok" && c.remedy && <div className="muted">{c.remedy}{c.command && <> <code>{c.command}</code></>}</div>}</li>
      ))}</ul>
    </div>
  );
}

interface SetupStatus { disponibile: boolean; log?: string; aggiornato_il?: string; passi: { id: string; stato: string; titolo: string }[] }

function Setup() {
  const { t, client } = useApp();
  const [status, setStatus] = useState<SetupStatus | null>(null);
  useEffect(() => { client.get<SetupStatus>("/api/setup/status").then(setStatus, () => setStatus(null)); }, [client]);
  return (
    <div className="card">
      <h2>Setup</h2>
      {status && !status.disponibile && <p className="muted">{t("ops.setup.none")}</p>}
      {status?.disponibile && <p className="muted">{status.log} · {status.aggiornato_il}</p>}
      <ul>{(status?.passi ?? []).map((s) => <li key={s.id}>{s.stato} — {s.titolo}</li>)}</ul>
    </div>
  );
}

function Jobs() {
  const { t, client, route, navigate, project, alert, reloadProjects } = useApp();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [log, setLog] = useState("");
  const offset = useRef(0);
  const selectedId = route.params.job;
  const selected = jobs.find((j) => j.id === selectedId) ?? null;
  const reload = useCallback(() => client.get<{ job: Job[] }>("/api/jobs").then((b) => setJobs(b.job), () => undefined), [client]);

  useEffect(() => { void reload(); }, [reload]);
  useEffect(() => {
    if (!selectedId && jobs.length) {
      const first = activeJob(jobs) ?? history(jobs)[0];
      if (first) navigate(["altro", "job"], { progetto: project?.slug ?? "", job: first.id });
    }
  }, [jobs, selectedId, navigate, project]);

  useEffect(() => {
    setLog(""); offset.current = 0;
    if (!selectedId) return;
    let stop = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      let got = false;
      try {
        const part = await client.get<{ testo: string; offset: number }>(`/api/jobs/${encodeURIComponent(selectedId)}/log?offset=${offset.current}`);
        offset.current = part.offset;
        got = part.testo.length > 0;
        if (got) setLog((prev) => prev + part.testo);
        const list = await client.get<{ job: Job[] }>("/api/jobs");
        if (stop) return;
        setJobs(list.job);
        const delay = nextPoll(list.job.find((j) => j.id === selectedId) ?? null, got);
        if (delay !== null) timer = setTimeout(() => void tick(), delay);
      } catch { /* the next manual reload recovers */ }
    };
    void tick();
    return () => { stop = true; if (timer) clearTimeout(timer); };
  }, [client, selectedId]);

  const cancel = () => selected && client.post(`/api/jobs/${encodeURIComponent(selected.id)}/cancel`, {}).then(() => { alert("info", t("ops.job.cancelled")); void reload(); }, fail(alert));
  const pct = selected ? jobPercent(selected) : null;
  const finished = selected && !isActive(selected) ? selected.id : "";
  useEffect(() => { if (finished) void reloadProjects(); }, [finished, reloadProjects]);

  return (
    <div className="split-pane">
      <div className="card pane">
        <h2>{t("ops.jobs")}</h2>
        {jobs.length === 0 && <p className="muted">{t("ops.jobs.none")}</p>}
        <ul>{history(jobs).map((j) => (
          <li key={j.id}>
            <a href={`#/altro/job?job=${encodeURIComponent(j.id)}`} aria-current={j.id === selectedId ? "true" : undefined}
              onClick={(e) => { e.preventDefault(); navigate(["altro", "job"], { progetto: project?.slug ?? "", job: j.id }); }}>
              <span className={`dot ${jobLevel(j.stato)}`} aria-hidden="true" /> {j.tipo} {j.progetto ?? ""} — {j.stato}
            </a>
          </li>
        ))}</ul>
      </div>
      <div className="card pane">
        {selected ? (
          <>
            <h2>{selected.tipo} {selected.progetto ?? ""} — {selected.stato}</h2>
            {pct !== null && <progress value={pct} max={100} aria-label={t("art.progress")} />}
            {isActive(selected) && <button onClick={cancel}>{t("ops.job.cancel")}</button>}
            <pre className="mono joblog" aria-live="polite">{visibleLog(log) || t("ops.job.nolog")}</pre>
          </>
        ) : <p className="muted">{t("ops.jobs.pick")}</p>}
      </div>
    </div>
  );
}

interface Info { versione: string; licenza: string; cartella_dati: string; plugin: string; percorsi: Record<string, string> }

function Information() {
  const { t, client } = useApp();
  const [info, setInfo] = useState<Info | null>(null);
  useEffect(() => { client.get<Info>("/api/info").then(setInfo, () => setInfo(null)); }, [client]);
  if (!info) return null;
  return (
    <div className="card">
      <h2>{t("ops.info")}</h2>
      <p>LIMET2 {info.versione} · {info.licenza}</p>
      <dl>
        <dt>{t("ops.info.data")}</dt><dd className="mono">{info.cartella_dati}</dd>
        <dt>{t("ops.info.plugin")}</dt><dd className="mono">{info.plugin}</dd>
        {Object.entries(info.percorsi).map(([k, v]) => <Fragment key={k}><dt>{k}</dt><dd className="mono">{v}</dd></Fragment>)}
      </dl>
    </div>
  );
}

/** Compact list of the latest jobs, shown beside the operation forms. */
function RecentJobs() {
  const { t, client, project } = useApp();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  useEffect(() => {
    let live = true;
    const pull = () => client.get<{ job: Job[] }>("/api/jobs").then((b) => live && setJobs(b.job), () => live && setJobs(null));
    void pull();
    const timer = window.setInterval(pull, 5000);
    return () => { live = false; window.clearInterval(timer); };
  }, [client]);
  const q = project ? `?progetto=${encodeURIComponent(project.slug)}` : "";
  return (
    <div className="card">
      <h3>{t("ops.jobs")}</h3>
      {jobs === null ? <p className="muted">—</p> : jobs.length === 0 ? <p className="muted">{t("ops.jobs.none")}</p> : (
        <ul className="plain">{history(jobs).slice(0, 6).map((j) => (
          <li key={j.id}><a href={`#/altro/job${q}${q ? "&" : "?"}job=${encodeURIComponent(j.id)}`}><span className={`dot ${jobLevel(j.stato)}`} aria-hidden="true" /> {j.tipo} {j.progetto ?? ""} — {j.stato}</a></li>
        ))}</ul>
      )}
      <a href={`#/altro/job${q}`}>{t("home.jobs.all")}</a>
    </div>
  );
}

const WITH_JOBS = new Set(["reindex", "analizza"]);

const PANELS = { reindex: Reindex, analizza: Analyze, diagnostica: Diagnostics, setup: Setup, job: Jobs, informazioni: Information } as const;

/** UI-14 and UI-15: maintenance operations, jobs and information. The Playground never appears here. */
export default function Other() {
  const { t, route, project } = useApp();
  const section = sectionOf(route.path);
  const Panel = PANELS[section];
  return (
    <section className="page-stack">
      <nav className="segmented" aria-label={t("nav.altro")}>
        {SECTIONS.map((s) => (
          <a key={s} href={`#/altro/${s}${project ? `?progetto=${encodeURIComponent(project.slug)}` : ""}`} aria-current={s === section ? "page" : undefined}>{t(`ops.tab.${s}` as "ops.tab.job")}</a>
        ))}
      </nav>
      {WITH_JOBS.has(section) ? <div className="two-col"><Panel /><RecentJobs /></div> : <Panel />}
    </section>
  );
}
