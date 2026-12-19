import { useEffect, useState } from "react";
import { buildCommand } from "../commands";
import { useApp } from "../context";
import { type Cycle, type CycleScope, filterCycles, missingDocs, orderCycles, percent, progressLabel } from "../artifacts";
import { parseMarkdown, type Block, type Inline } from "../markdown";

function InlineView({ items }: { items: Inline[] }) {
  return (
    <>
      {items.map((n, i) => {
        if (n.kind === "code") return <code key={i}>{n.text}</code>;
        if (n.kind === "strong") return <strong key={i}><InlineView items={n.inline} /></strong>;
        if (n.kind === "em") return <em key={i}><InlineView items={n.inline} /></em>;
        if (n.kind === "link") return <a key={i} href={n.href} target="_blank" rel="noreferrer noopener">{n.text}</a>;
        return <span key={i}>{n.text}</span>;
      })}
    </>
  );
}

function BlockView({ block }: { block: Block }) {
  switch (block.kind) {
    case "heading": { const H = `h${Math.min(block.level + 1, 6)}` as "h2"; return <H><InlineView items={block.inline} /></H>; }
    case "paragraph": return <p><InlineView items={block.inline} /></p>;
    case "code": return <pre className="mono">{block.text}</pre>;
    case "quote": return <blockquote><InlineView items={block.inline} /></blockquote>;
    case "rule": return <hr />;
    case "list": {
      const L = block.ordered ? "ol" : "ul";
      return <L>{block.items.map((it, i) => <li key={i} style={block.depth[i] ? { marginLeft: `${block.depth[i] * 20}px` } : undefined}><InlineView items={it} /></li>)}</L>;
    }
    case "table":
      return (
        <table>
          {block.header.length > 0 && <thead><tr>{block.header.map((h, i) => <th key={i}><InlineView items={h} /></th>)}</tr></thead>}
          <tbody>{block.rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}><InlineView items={c} /></td>)}</tr>)}</tbody>
        </table>
      );
  }
}

export function MarkdownView({ source }: { source: string }) {
  return <div className="markdown">{parseMarkdown(source).map((b, i) => <BlockView key={i} block={b} />)}</div>;
}

export default function Artifacts() {
  const { t, client, project, shell, route, navigate, alert } = useApp();
  const [cycles, setCycles] = useState<Cycle[] | null>(null);
  const [doc, setDoc] = useState<{ file: string; contenuto: string } | null>(null);
  const [taskNo, setTaskNo] = useState("");
  const [scope, setScope] = useState<CycleScope>("all");
  const [filter, setFilter] = useState("");
  const slug = project?.slug;
  const file = route.params.file;

  useEffect(() => {
    if (!slug) return;
    client.get<{ cicli: Cycle[] }>(`/api/artifacts?project=${encodeURIComponent(slug)}`).then((b) => setCycles(b.cicli), () => setCycles([]));
  }, [client, slug]);

  useEffect(() => {
    setDoc(null);
    if (!slug || !file) return;
    client.get<{ file: string; contenuto: string }>(`/api/artifacts?project=${encodeURIComponent(slug)}&file=${encodeURIComponent(file)}`)
      .then(setDoc, (e) => alert("error", t("art.unreadable"), e?.failure?.rimedio));
  }, [client, slug, file, alert, t]);

  const copyCommand = (action: "test" | "archive" | "task", text = "") => {
    if (!project) return;
    const command = buildCommand({ action, text, root: project.root, destination: "cli", shell });
    if (command === null) { alert("warning", t("art.task.n")); return; }
    navigator.clipboard?.writeText(command).then(() => alert("info", t("copied")), () => alert("warning", command));
  };
  const open = (path: string) => navigate(["artefatti"], { progetto: slug ?? "", file: path });

  const ordered = orderCycles(filterCycles(cycles ?? [], scope, filter));
  const groups: [string, Cycle[]][] = [[t("art.active"), ordered.filter((c) => c.stato === "attivo")], [t("art.archived"), ordered.filter((c) => c.stato === "archiviato")]];
  const area = (c: Cycle) => (c.stato === "attivo" ? "changes" : "archive");

  return (
    <section className="page-stack">
      <div className="card searchbar">
        <input type="search" className="grow" value={filter} placeholder={t("art.filter")} aria-label={t("art.filter")} onChange={(e) => setFilter(e.target.value)} />
        <div className="segmented" role="group">
          {(["all", "attivo", "archiviato"] as const).map((s) => <button key={s} type="button" aria-pressed={scope === s} onClick={() => setScope(s)}>{t(`art.scope.${s}` as "art.scope.all")}</button>)}
        </div>
      </div>
      <div className="split-pane">
      <div className="pane">
        {cycles && cycles.length === 0 && <p className="muted">{t("art.empty")}</p>}
        {cycles && cycles.length > 0 && ordered.length === 0 && <p className="muted">{t("art.nomatch")}</p>}
        {groups.map(([title, list]) => list.length > 0 && (
          <div key={title}>
            <h2>{title}</h2>
            {list.map((c) => {
              const missing = missingDocs(c);
              const pct = percent(c.avanzamento);
              return (
                <article key={c.id} className="card" id={c.id}>
                  <strong>{c.id}</strong>{" "}
                  <span className="muted">{t("art.progress")} {progressLabel(c.avanzamento)}{pct !== null ? ` (${pct}%)` : ""}</span>
                  {pct !== null && <progress value={pct} max={100} aria-label={t("art.progress")} />}
                  <ul>{c.documenti.map((d) => (
                    <li key={d.nome}>{d.presente
                      ? <a href={`#/artefatti?file=${encodeURIComponent(`limet/${area(c)}/${c.id}/${d.nome}`)}`} onClick={(e) => { e.preventDefault(); open(`limet/${area(c)}/${c.id}/${d.nome}`); }}>{d.nome}</a>
                      : <span className="muted">{d.nome} ✗</span>}</li>
                  ))}</ul>
                  <p className={missing.length ? "muted" : ""}>{missing.length ? `${t("art.missing")}: ${missing.join(", ")}` : t("art.complete")}</p>
                  {c.stato === "attivo" && (
                    <div className="quick">
                      <button onClick={() => copyCommand("test")}>{t("art.copy.test")}</button>
                      <button onClick={() => copyCommand("archive")}>{t("art.copy.archive")}</button>
                      <input aria-label={t("art.task.n")} placeholder="N" size={3} value={taskNo} onChange={(e) => setTaskNo(e.target.value)} />
                      <button onClick={() => copyCommand("task", taskNo)}>{t("art.copy.task")}</button>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        ))}
      </div>
      <aside className="card viewer pane" aria-label={doc?.file ?? t("art.pick")}>
        {doc ? (
          <>
            <p className="muted mono">{doc.file} · {t("art.readonly")} <button className="icon" aria-label={t("art.close")} onClick={() => navigate(["artefatti"], { progetto: slug ?? "" })}>×</button></p>
            <MarkdownView source={doc.contenuto} />
          </>
        ) : <p className="muted">{t("art.pick")}</p>}
      </aside>
      </div>
    </section>
  );
}
