import { useEffect, useState } from "react";
import { ACTIONS, buildCommand, resolveShell, type Action, type Destination } from "../commands";
import { useApp } from "../context";
import { Results, runSearch } from "./Search";

type Answer = Awaited<ReturnType<typeof runSearch>>;

export default function Home() {
  const { t, client, project, projects, setProject, general, setCommand, alert, route, navigate } = useApp();
  const [action, setAction] = useState<Action>((route.params.azione as Action) || "new");
  const [destination, setDestination] = useState<Destination>("cli");
  const [text, setText] = useState("");
  const [shellSetting, setShellSetting] = useState("auto");
  const [prepared, setPrepared] = useState<string | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [asked, setAsked] = useState("");

  useEffect(() => {
    client.get<{ campi: { chiave: string; valore: unknown }[] }>("/api/settings/generale")
      .then((b) => setShellSetting(String(b.campi.find((f) => f.chiave === "general.shell")?.valore ?? "auto")))
      .catch(() => undefined);
  }, [client]);

  useEffect(() => { setPrepared(null); setAnswer(null); setCommand(""); }, [action, destination, text, project, setCommand]);

  const prepare = async () => {
    if (!project) return;
    if (action === "search") {
      try { setAnswer(await runSearch(client, { query: text, project: project.slug, limite: 5, collegati: true, ambito: "knowledge" })); setAsked(text); }
      catch { setAnswer(null); }
      return;
    }
    const built = buildCommand({ action, text, root: project.root, destination, shell: resolveShell(shellSetting, navigator.platform) });
    if (built === null) { alert("warning", t("home.task.hint")); return; }
    setPrepared(built);
    setCommand(built);
  };
  const copy = () => prepared && navigator.clipboard?.writeText(prepared).then(() => alert("info", t("copied")), () => alert("warning", prepared));

  return (
    <section>
      <h2 className="greeting">{t("home.greeting", { name: general.displayName || t("user.name") })}</h2>
      {!project ? <p className="muted">{t("home.noproject")}</p> : (
        <form className="card form" onSubmit={(e) => { e.preventDefault(); void prepare(); }}>
          <label>{t("home.text")}<textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <label>{t("project.label")}
            <select value={project.slug} onChange={(e) => setProject(e.target.value)}>{projects.map((p) => <option key={p.slug} value={p.slug}>{p.nome}</option>)}</select>
          </label>
          <label>{t("home.action")}
            <select value={action} onChange={(e) => setAction(e.target.value as Action)}>{ACTIONS.map((a) => <option key={a} value={a}>{t(`action.${a}` as const)}</option>)}</select>
          </label>
          {action !== "search" && (
            <label>{t("home.dest")}
              <select value={destination} onChange={(e) => setDestination(e.target.value as Destination)}>
                <option value="cli">{t("home.dest.cli")}</option><option value="vscode">{t("home.dest.vscode")}</option>
              </select>
            </label>
          )}
          {action === "task" && <p className="muted">{t("home.task.hint")}</p>}
          <button className="primary">{t("home.prepare")}</button>
        </form>
      )}
      <div className="quick">
        {ACTIONS.filter((a) => a !== "search").map((a) => <button key={a} onClick={() => setAction(a)}>{t(`action.${a}` as const)}</button>)}
        <button onClick={() => navigate(["cerca"], project ? { progetto: project.slug } : {})}>{t("action.search")}</button>
      </div>
      {prepared !== null && (
        <div className="card">
          <p className="muted">{t("home.preview")}</p>
          <pre className="mono" data-testid="comando">{prepared}</pre>
          <button className="primary" onClick={copy}>{t("home.copy")}</button>
          <p className="muted">{t("home.note")}</p>
        </div>
      )}
      {answer && <Results answer={answer} query={asked} />}
    </section>
  );
}
