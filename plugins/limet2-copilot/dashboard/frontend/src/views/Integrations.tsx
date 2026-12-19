import { Fragment, useCallback, useEffect, useState } from "react";
import { bySeverity, type DoctorCheck, type DoctorReport } from "../artifacts";
import { useApp } from "../context";
import { type Job, qdrantControls, type QdrantState } from "../ops";

interface QdrantView extends QdrantState { url: string; versione?: string | null; dettaglio?: string | null }
interface CopilotView { disponibile: boolean; versione?: string; plugin?: { installato: boolean; versione?: string | null; abilitato?: boolean | null } | null }

function Card({ title, level, children }: { title: string; level?: string; children: React.ReactNode }) {
  return (
    <article className="card">
      <h2>{level && <span className={`dot ${level}`} aria-hidden="true" />} {title}</h2>
      {children}
    </article>
  );
}

/** UI-13: one card per integration, with the actions the dashboard is allowed to run. */
export default function Integrations() {
  const { t, client, project, navigate, alert, lang } = useApp();
  const [qdrant, setQdrant] = useState<QdrantView | null | undefined>(undefined);
  const [copilot, setCopilot] = useState<CopilotView | null | undefined>(undefined);
  const [report, setReport] = useState<DoctorReport | null | undefined>(undefined);
  const [busy, setBusy] = useState(false);
  const slug = project?.slug;

  const load = useCallback(() => {
    client.get<QdrantView>("/api/qdrant").then(setQdrant, () => setQdrant(null));
    client.get<DoctorReport>(`/api/doctor?lang=${lang}${slug ? `&project=${encodeURIComponent(slug)}` : ""}`).then(setReport, () => setReport(null));
  }, [client, slug, lang]);

  useEffect(() => {
    load();
    client.get<CopilotView>("/api/copilot").then(setCopilot, () => setCopilot(null));
  }, [client, load]);

  const check = (id: string): DoctorCheck | undefined => report?.checks.find((c) => c.id === id);
  const fail = (e: unknown) => alert("error", (e as Error).message, (e as { failure?: { rimedio?: string } })?.failure?.rimedio);

  const qdrantAction = (action: "start" | "stop" | "restart") => {
    setBusy(true);
    client.post<QdrantView>(`/api/qdrant/${action}`, {}).then((s) => { setQdrant(s); load(); }, fail).finally(() => setBusy(false));
  };
  const startJob = (path: string, body: Record<string, unknown>) =>
    client.post<Job>(path, body).then((job) => { alert("info", t("int.job.started")); navigate(["altro", "job"], { progetto: slug ?? "", job: job.id }); }, fail);

  const controls = qdrantControls(qdrant ?? null);
  const waiting = (v: unknown) => (v === undefined ? t("int.loading") : t("int.unknown"));
  const line = (c?: DoctorCheck) => (c ? `${c.cause}${c.remedy && c.status !== "ok" ? ` — ${c.remedy}` : ""}` : report ? t("int.notchecked") : waiting(report));
  const shown = new Set(["qdrant", "ollama", "graphify", "db", "uv", "venv", "plugin", "vcs", "project"]);
  const known = new Set(["data-dir", "config", "foreign-graphify", "foreign-qdrant"]);
  const others = (report?.checks ?? []).filter((c) => !shown.has(c.id));

  const entries: { key: string; level?: string; node: React.ReactNode }[] = [
    {
      key: "qdrant", level: qdrant ? (qdrant.raggiungibile ? "ok" : "error") : undefined,
      node: (
        <Card title="Qdrant" level={qdrant ? (qdrant.raggiungibile ? "ok" : "error") : undefined}>
          {qdrant ? <p>{qdrant.stato} · {qdrant.url}{qdrant.versione ? ` · ${qdrant.versione}` : ""}</p> : <p className="muted">{waiting(qdrant)}</p>}
          {controls.blocked === "external" && <p className="muted">{t("int.qdrant.external")}</p>}
          {controls.blocked === "foreign" && <p className="muted">{t("int.qdrant.foreign")}</p>}
          <div className="quick">
            <button disabled={busy || !controls.start} onClick={() => qdrantAction("start")}>{t("int.start")}</button>
            <button disabled={busy || !controls.stop} onClick={() => qdrantAction("stop")}>{t("int.stop")}</button>
            <button disabled={busy || !controls.restart} onClick={() => qdrantAction("restart")}>{t("int.restart")}</button>
          </div>
        </Card>
      ),
    },
    {
      key: "ollama", level: check("ollama")?.status,
      node: (
        <Card title="Ollama" level={check("ollama")?.status}>
          <p>{line(check("ollama"))}</p>
          <button onClick={() => startJob("/api/ollama/pull", {})}>{t("int.ollama.pull")}</button>
          <p className="muted">{t("int.ollama.hint")}</p>
        </Card>
      ),
    },
    {
      key: "graphify", level: check("graphify")?.status,
      node: (
        <Card title="Graphify" level={check("graphify")?.status}>
          <p>{line(check("graphify"))}</p>
          <button disabled={!slug} onClick={() => slug && startJob("/api/graphify", { project: slug })}>{t("int.graphify.build")}</button>
        </Card>
      ),
    },
    {
      key: "db", level: check("db")?.status,
      node: (
        <Card title={t("int.db")} level={check("db")?.status}>
          <p>{line(check("db"))}</p>
          <button onClick={() => navigate(["impostazioni", "database"], { progetto: slug ?? "" })}>{t("int.settings")}</button>
        </Card>
      ),
    },
    {
      key: "env", level: check("venv")?.status ?? check("uv")?.status,
      node: (
        <Card title={t("int.env")} level={check("venv")?.status ?? check("uv")?.status}>
          <p>uv: {line(check("uv"))}</p>
          <p>{line(check("venv"))}</p>
        </Card>
      ),
    },
    {
      key: "vcs", level: check("vcs")?.status,
      node: (
        <Card title={t("int.repos")} level={check("vcs")?.status}>
          {project && project.collegati.length > 0
            ? <ul>{project.collegati.map((s) => <li key={s}>{s}</li>)}</ul>
            : <p className="muted">{t("int.repos.none")}</p>}
          <p className="muted">{line(check("vcs"))}</p>
          <button onClick={() => navigate(["impostazioni", "repository"], { progetto: slug ?? "" })}>{t("int.settings")}</button>
        </Card>
      ),
    },
    {
      key: "copilot", level: copilot ? (copilot.disponibile ? "ok" : "warn") : undefined,
      node: (
        <Card title="GitHub Copilot CLI" level={copilot ? (copilot.disponibile ? "ok" : "warn") : undefined}>
          {copilot?.disponibile
            ? <p>{copilot.versione} · {copilot.plugin?.installato ? `${t("int.plugin")} ${copilot.plugin.versione ?? ""}${copilot.plugin.abilitato === false ? ` (${t("int.disabled")})` : ""}` : t("int.plugin.missing")}</p>
            : <p className="muted">{copilot === undefined ? t("int.loading") : t("int.copilot.missing")}</p>}
        </Card>
      ),
    },
    ...others.map((c) => ({ key: `check-${c.id}`, level: c.status as string, node: <Card title={known.has(c.id) ? t(`int.check.${c.id}` as "int.check.config") : c.title} level={c.status}><p>{line(c)}</p></Card> })),
  ];

  return (
    <section className="cards">
      {(report === undefined || qdrant === undefined || copilot === undefined ? entries : bySeverity(entries)).map((e) => <Fragment key={e.key}>{e.node}</Fragment>)}
    </section>
  );
}