import { useEffect, useState } from "react";
import { ApiError } from "../api";
import { useApp } from "../context";
import { isActive, type Job } from "../ops";
import { emptyWizard, initPayload, slugPreview, STEPS, stepProblem } from "../wizard";

interface Listing { percorso: string; superiore: string | null; cartelle: { nome: string; percorso: string }[] }

function FolderPicker({ start, onPick }: { start: string; onPick(path: string): void }) {
  const { t, client } = useApp();
  const [listing, setListing] = useState<Listing | null>(null);
  const load = (path: string) => client.get<Listing>(`/api/fs/browse?path=${encodeURIComponent(path)}`).then(setListing, () => undefined);
  return (
    <div className="card">
      <button type="button" onClick={() => load(start)}>{t("new.browse")}</button>
      {listing && (
        <>
          <p className="mono">{listing.percorso}</p>
          {listing.superiore !== null && <button type="button" onClick={() => load(listing.superiore ?? "")}>{t("new.up")}</button>}
          <ul>{listing.cartelle.map((c) => <li key={c.percorso}><button type="button" onClick={() => load(c.percorso)}>{c.nome}</button></li>)}</ul>
          {listing.percorso && <button type="button" className="primary" onClick={() => { onPick(listing.percorso); setListing(null); }}>{t("new.choose")}</button>}
        </>
      )}
    </div>
  );
}

function Wizard() {
  const { t, client, alert, reloadProjects } = useApp();
  const [step, setStep] = useState(1);
  const [w, setW] = useState(emptyWizard());
  const [jobId, setJobId] = useState("");
  const problem = stepProblem(step, w);
  const patch = (p: Partial<typeof w>) => setW({ ...w, ...p });

  const start = async () => {
    try {
      const job = await client.post<{ id: string }>("/api/init", initPayload(w));
      setJobId(job.id);
    } catch (error) {
      if (error instanceof ApiError) alert("error", `${error.failure.errore}: ${error.failure.causa}`, error.failure.rimedio);
    }
  };

  useEffect(() => {
    if (!jobId) return;
    let stop = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      try {
        const list = await client.get<{ job: Job[] }>("/api/jobs");
        if (stop) return;
        const mine = list.job.find((j) => j.id === jobId);
        void reloadProjects();
        if (!mine || isActive(mine)) timer = setTimeout(() => void tick(), 1500);
      } catch { timer = setTimeout(() => void tick(), 3000); }
    };
    void tick();
    return () => { stop = true; if (timer) clearTimeout(timer); };
  }, [jobId, client, reloadProjects]);

  if (jobId) {
    return <div className="card"><p>{t("new.started")}</p><a href={`#/altro/job?job=${encodeURIComponent(jobId)}`}>{t("new.seeJob")}</a></div>;
  }
  return (
    <form className="card form" onSubmit={(e) => e.preventDefault()}>
      <p className="muted">{t("new.step", { n: step, total: STEPS })} · {t(`new.s${step}` as "new.s1")}</p>
      {step === 1 && (
        <>
          <label>{t("new.name")}<input value={w.name} onChange={(e) => patch({ name: e.target.value })} autoFocus /></label>
          <p className="muted">{t("new.slug")}: <code>{slugPreview(w.name) || "—"}</code></p>
        </>
      )}
      {step === 2 && (
        <>
          <label>{t("new.root")}<input value={w.root} onChange={(e) => patch({ root: e.target.value })} /></label>
          <FolderPicker start={w.root} onPick={(root) => patch({ root })} />
        </>
      )}
      {step === 3 && (
        <>
          {w.docs.map((d, i) => (
            <div key={i}>
              <input aria-label={t("new.s3")} value={d} onChange={(e) => patch({ docs: w.docs.map((x, j) => (j === i ? e.target.value : x)) })} />{" "}
              <button type="button" onClick={() => patch({ docs: w.docs.filter((_, j) => j !== i) })}>{t("new.docs.remove")}</button>
            </div>
          ))}
          <button type="button" onClick={() => patch({ docs: [...w.docs, ""] })}>{t("new.docs.add")}</button>
        </>
      )}
      {step === 4 && (
        <>
          <label><input type="checkbox" checked={w.graphify} onChange={(e) => patch({ graphify: e.target.checked })} /> {t("new.graphify")}</label>
          <label><input type="checkbox" checked={w.analyze} onChange={(e) => patch({ analyze: e.target.checked })} /> {t("new.analyze")}</label>
        </>
      )}
      {step === 5 && <pre className="mono">{JSON.stringify(initPayload(w), null, 2)}</pre>}
      {problem && <p role="alert" style={{ color: "var(--danger)" }}>{t(problem as "new.err.name")}</p>}
      <div>
        <button type="button" disabled={step === 1} onClick={() => setStep(step - 1)}>{t("new.back")}</button>{" "}
        {step < STEPS
          ? <button type="button" className="primary" disabled={problem !== null} onClick={() => setStep(step + 1)}>{t("new.next")}</button>
          : <button type="button" className="primary" onClick={start}>{t("new.start")}</button>}
      </div>
    </form>
  );
}

export default function New() {
  const { t, navigate } = useApp();
  const [tab, setTab] = useState<"project" | "change">("project");
  return (
    <section>
      <div role="tablist">
        <button role="tab" aria-selected={tab === "project"} onClick={() => setTab("project")}>{t("new.tab.project")}</button>{" "}
        <button role="tab" aria-selected={tab === "change"} onClick={() => setTab("change")}>{t("new.tab.change")}</button>
      </div>
      {tab === "project" ? <Wizard /> : (
        <div className="card">
          <p className="muted">{t("new.change.hint")}</p>
          <button className="primary" onClick={() => navigate([], { azione: "new" })}>{t("new.change.open")}</button>
        </div>
      )}
    </section>
  );
}
