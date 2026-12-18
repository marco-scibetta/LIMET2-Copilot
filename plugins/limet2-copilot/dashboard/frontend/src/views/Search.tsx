import { useState } from "react";
import { ApiError } from "../api";
import { useApp } from "../context";
import { clampLimit, excerpt, highlight, type Hit } from "../search";

interface ArtifactHit {
  file: string;
  riga: number;
  estratto: string;
  nel_nome: boolean;
}

interface Answer {
  ambito: "knowledge" | "artefatti";
  risultati: (Hit | ArtifactHit)[];
  errori?: { progetto: string; errore: string }[];
}

export function Marked({ text, query }: { text: string; query: string }) {
  return (
    <>
      {highlight(text, query).map((s, i) => (s.hit ? <mark key={i}>{s.text}</mark> : <span key={i}>{s.text}</span>))}
    </>
  );
}

export function Results({ answer, query }: { answer: Answer; query: string }) {
  const { t, navigate, project, alert } = useApp();
  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => alert("info", t("copied")), () => alert("warning", text));
  if (answer.risultati.length === 0 && !answer.errori?.length) return <p className="muted">{t("search.none")}</p>;
  return (
    <div className="results">
      {answer.errori?.map((e) => <div key={e.progetto} className="alert warning"><div className="body">{e.progetto}: {e.errore}</div></div>)}
      {answer.risultati.map((r, i) =>
        "file" in r ? (
          <article key={i} className="card">
            <strong className="mono">{r.file}:{r.riga}</strong>
            <p><Marked text={r.estratto} query={query} /></p>
            <button onClick={() => copy(r.file)}>{t("search.copyPath")}</button>{" "}
            <button onClick={() => navigate(["artefatti"], { progetto: project?.slug ?? "", file: r.file })}>{t("search.openArtifact")}</button>
          </article>
        ) : (
          <article key={i} className="card">
            <strong>{r.titolo}</strong>{" "}
            <span className="muted">{t("search.score")} {r.punteggio.toFixed(2)} · {r.progetto} · {r.chunk + 1}/{r.totale}</span>
            <p><Marked text={excerpt(r.testo)} query={query} /></p>
            <span className="mono muted">{r.fonte}</span>{" "}
            <button onClick={() => copy(r.fonte)}>{t("search.copyPath")}</button>
          </article>
        ),
      )}
    </div>
  );
}

export async function runSearch(
  client: ReturnType<typeof useApp>["client"],
  body: { query: string; project: string; limite: number; collegati: boolean; ambito: "knowledge" | "artefatti" },
): Promise<Answer> {
  return client.post<Answer>("/api/search", { query: body.query, project: body.project, limite: clampLimit(body.limite), collegati: body.collegati, ambito: body.ambito });
}

export default function Search() {
  const { t, client, project, projects, setProject, alert } = useApp();
  const [query, setQuery] = useState("");
  const [limit, setLimit] = useState(5);
  const [linked, setLinked] = useState(true);
  const [scope, setScope] = useState<"knowledge" | "artefatti">("knowledge");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [asked, setAsked] = useState("");
  const [busy, setBusy] = useState(false);

  const go = async () => {
    if (!project || !query.trim()) return;
    setBusy(true);
    try {
      setAnswer(await runSearch(client, { query, project: project.slug, limite: limit, collegati: linked, ambito: scope }));
      setAsked(query);
    } catch (error) {
      if (error instanceof ApiError) alert("error", `${error.failure.errore}: ${error.failure.causa}`, error.failure.rimedio);
      setAnswer(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section>
      <form className="card form" onSubmit={(e) => { e.preventDefault(); void go(); }}>
        <label>{t("search.query")}<input value={query} onChange={(e) => setQuery(e.target.value)} autoFocus /></label>
        <label>{t("project.label")}
          <select value={project?.slug ?? ""} onChange={(e) => setProject(e.target.value)}>
            {projects.map((p) => <option key={p.slug} value={p.slug}>{p.nome}</option>)}
          </select>
        </label>
        <label>{t("search.scope")}
          <select value={scope} onChange={(e) => setScope(e.target.value as typeof scope)}>
            <option value="knowledge">{t("search.scope.knowledge")}</option>
            <option value="artefatti">{t("search.scope.artefatti")}</option>
          </select>
        </label>
        <label>{t("search.limit")}<input type="number" min={1} max={20} value={limit} onChange={(e) => setLimit(clampLimit(Number(e.target.value)))} /></label>
        <label><input type="checkbox" checked={linked} onChange={(e) => setLinked(e.target.checked)} /> {t("search.linked")}</label>
        <button className="primary" disabled={busy || !project || !query.trim()}>{busy ? t("search.running") : t("search.go")}</button>
      </form>
      {answer && <Results answer={answer} query={asked} />}
    </section>
  );
}
