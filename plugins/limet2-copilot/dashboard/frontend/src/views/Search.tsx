import { useEffect, useState } from "react";
import { ApiError } from "../api";
import { useApp } from "../context";
import { clampLimit, excerpt, highlight, type Hit } from "../search";
import { MarkdownView } from "./Artifacts";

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

export function Results({ answer, query, selected, onSelect }: { answer: Answer; query: string; selected?: number; onSelect?: (index: number) => void }) {
  const { t, navigate, project, alert } = useApp();
  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => alert("info", t("copied")), () => alert("warning", text));
  if (answer.risultati.length === 0 && !answer.errori?.length) return <p className="muted">{t("search.none")}</p>;
  return (
    <div className="results">
      {answer.errori?.map((e) => <div key={e.progetto} className="alert warning"><div className="body">{e.progetto}: {e.errore}</div></div>)}
      {answer.risultati.map((r, i) =>
        "file" in r ? (
          <article key={i} className={`card hit${selected === i ? " selected" : ""}`} onClick={() => onSelect?.(i)}>
            <strong className="mono">{r.file}:{r.riga}</strong>
            <p><Marked text={r.estratto} query={query} /></p>
            <button onClick={(e) => { e.stopPropagation(); copy(r.file); }}>{t("search.copyPath")}</button>{" "}
            <button onClick={(e) => { e.stopPropagation(); navigate(["artefatti"], { progetto: project?.slug ?? "", file: r.file }); }}>{t("search.openArtifact")}</button>
          </article>
        ) : (
          <article key={i} className={`card hit${selected === i ? " selected" : ""}`} onClick={() => onSelect?.(i)}>
            <strong>{r.titolo}</strong>{" "}
            <span className="muted">{t("search.score")} {r.punteggio.toFixed(2)} · {r.progetto} · {r.chunk + 1}/{r.totale}</span>
            <p><Marked text={excerpt(r.testo)} query={query} /></p>
            <span className="mono muted">{r.fonte}</span>{" "}
            <button onClick={(e) => { e.stopPropagation(); copy(r.fonte); }}>{t("search.copyPath")}</button>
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
  const { t, client, project, alert } = useApp();
  const [query, setQuery] = useState("");
  const [limit, setLimit] = useState(5);
  const [linked, setLinked] = useState(true);
  const [scope, setScope] = useState<"knowledge" | "artefatti">("knowledge");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [asked, setAsked] = useState("");
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState(0);
  const [source, setSource] = useState<string | null>(null);

  const go = async () => {
    if (!project || !query.trim()) return;
    setBusy(true);
    try {
      setAnswer(await runSearch(client, { query, project: project.slug, limite: limit, collegati: linked, ambito: scope }));
      setAsked(query);
      setSelected(0);
    } catch (error) {
      if (error instanceof ApiError) alert("error", `${error.failure.errore}: ${error.failure.causa}`, error.failure.rimedio);
      setAnswer(null);
    } finally {
      setBusy(false);
    }
  };

  const hit = answer?.risultati[selected];
  const file = hit && "file" in hit ? hit.file : null;
  const slug = project?.slug;

  useEffect(() => {
    setSource(null);
    if (!slug || !file) return;
    let live = true;
    client.get<{ contenuto: string }>(`/api/artifacts?project=${encodeURIComponent(slug)}&file=${encodeURIComponent(file)}`)
      .then((b) => live && setSource(b.contenuto), () => live && setSource(null));
    return () => { live = false; };
  }, [client, slug, file]);

  return (
    <section className="page-stack">
      <form className="card searchbar" onSubmit={(e) => { e.preventDefault(); void go(); }}>
        <input type="search" className="grow" value={query} placeholder={t("search.query")} aria-label={t("search.query")} onChange={(e) => setQuery(e.target.value)} autoFocus />
        <select value={scope} aria-label={t("search.scope")} onChange={(e) => setScope(e.target.value as typeof scope)}>
          <option value="knowledge">{t("search.scope.knowledge")}</option>
          <option value="artefatti">{t("search.scope.artefatti")}</option>
        </select>
        <input type="number" min={1} max={20} size={3} value={limit} aria-label={t("search.limit")} title={t("search.limit")} onChange={(e) => setLimit(clampLimit(Number(e.target.value)))} />
        <label className="inline"><input type="checkbox" checked={linked} onChange={(e) => setLinked(e.target.checked)} /> {t("search.linked")}</label>
        <button className="primary" disabled={busy || !project || !query.trim()}>{busy ? t("search.running") : t("search.go")}</button>
      </form>
      {!answer ? (
        <div className="card empty">
          <h3>{t("search.empty.title")}</h3>
          <p className="muted">{t("search.empty.hint")}</p>
        </div>
      ) : (
        <div className="split-pane">
          <div className="pane">
            <p className="muted">{t("search.count", { n: answer.risultati.length })}</p>
            <Results answer={answer} query={asked} selected={selected} onSelect={setSelected} />
          </div>
          <aside className="pane card" aria-label={t("search.preview")}>
            {!hit ? <p className="muted">{t("search.preview.pick")}</p> : "file" in hit
              ? (source !== null ? <MarkdownView source={source} /> : <p><Marked text={hit.estratto} query={asked} /></p>)
              : <><h3>{hit.titolo}</h3><p className="muted mono">{hit.fonte}</p><pre className="wrap"><Marked text={hit.testo} query={asked} /></pre></>}
          </aside>
        </div>
      )}
    </section>
  );
}