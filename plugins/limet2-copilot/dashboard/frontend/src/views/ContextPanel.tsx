import { useEffect, useState } from "react";
import { type Cycle, type DoctorReport, type SessionsAnswer, indicators, orderCycles, problemCount, progressLabel, resumeCommand, sessionsVisible } from "../artifacts";
import { useApp } from "../context";

const DOT: Record<string, string> = { ok: "var(--accent)", warn: "var(--warning)", error: "var(--danger)", info: "var(--info)" };

/** Sidebar block: active changes, recent Copilot sessions (UI-04) and the system status box (UI-05). */
export default function ContextPanel() {
  const { t, client, project, shell, alert } = useApp();
  const [cycles, setCycles] = useState<Cycle[]>([]);
  const [sessions, setSessions] = useState<SessionsAnswer | null>(null);
  const [report, setReport] = useState<DoctorReport | null>(null);
  const [hidden, setHidden] = useState(false);
  const slug = project?.slug;

  useEffect(() => {
    setCycles([]); setSessions(null);
    if (!slug) return;
    const q = `?project=${encodeURIComponent(slug)}`;
    client.get<{ cicli: Cycle[] }>(`/api/artifacts${q}`).then((b) => setCycles(b.cicli), () => undefined);
    client.get<SessionsAnswer>(`/api/sessions${q}`).then(setSessions, () => setSessions(null));
  }, [client, slug]);

  useEffect(() => {
    client.get<DoctorReport>(`/api/doctor${slug ? `?project=${encodeURIComponent(slug)}` : ""}`).then(setReport, () => setReport(null));
  }, [client, slug]);

  const active = orderCycles(cycles).filter((c) => c.stato === "attivo");
  const problems = problemCount(report);
  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => alert("info", t("copied")), () => alert("warning", text));

  return (
    <div className="label ctxpanel">
      <h3>{t("ctx.changes")}</h3>
      {active.length === 0 ? <p className="muted">{t("ctx.nochanges")}</p> : (
        <ul>{active.map((c) => (
          <li key={c.id}><a href={`#/artefatti?progetto=${encodeURIComponent(slug ?? "")}`}>{c.id}</a> <span className="muted">{progressLabel(c.avanzamento)}</span></li>
        ))}</ul>
      )}
      {sessionsVisible(sessions) && project && (
        <>
          <h3>{t("ctx.sessions")}</h3>
          <ul>{sessions!.sessioni.map((s) => (
            <li key={s.resumeId}>{s.name || s.resumeId.slice(0, 8)} <span className="muted">{s.branch ?? ""}</span>{" "}
              <button onClick={() => copy(resumeCommand(project.root, s.resumeId, shell))}>{t("ctx.resume")}</button></li>
          ))}</ul>
        </>
      )}
      {!hidden && report && (
        <div className="statusbox">
          <h3>{t("ctx.status")} <button className="icon" aria-label={t("ctx.hide")} onClick={() => setHidden(true)}>×</button></h3>
          <ul>{indicators(report).map((i) => (
            <li key={i.key} title={i.cause}><span aria-hidden="true" style={{ color: DOT[i.level] }}>●</span> {t(`ind.${i.key}` as "ind.env")} <span className="visually-hidden">{i.level}</span></li>
          ))}</ul>
          <a href="#/altro/diagnostica">{problems ? t("ctx.problems", { n: problems }) : t("ctx.allok")}</a>
        </div>
      )}
    </div>
  );
}
