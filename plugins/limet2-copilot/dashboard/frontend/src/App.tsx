import { useCallback, useEffect, useMemo, useState } from "react";
import { createClient, ApiError } from "./api";
import { Ctx, type Alert, type AppContext, type General, type Project } from "./context";
import { resolveShell, type Shell } from "./commands";
import ContextPanel from "./views/ContextPanel";
import { normalizeLang, translate, type Lang } from "./i18n";
import { buildHash, pageOf, parseHash, shortcutTarget, PAGES, type Route } from "./router";
import { viewFor } from "./views";

const PROJECT_KEY = "limet-project";
const NAV = PAGES.filter((p) => p !== "home" && p !== "impostazioni");

export default function App({ client }: { client: ReturnType<typeof createClient> }) {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const [lang, setLangState] = useState<Lang>("it");
  const [projects, setProjects] = useState<Project[]>([]);
  const [slug, setSlug] = useState<string>(() => localStorage.getItem(PROJECT_KEY) ?? "");
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [command, setCommand] = useState("");
  const [general, setGeneral] = useState<General>({ displayName: "", playground: false });
  const [version, setVersion] = useState("");
  const [shell, setShell] = useState<Shell>(() => resolveShell("auto", navigator.platform));
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);

  const alert = useCallback((kind: Alert["kind"], text: string, hint?: string) => {
    setAlerts((list) => [...list, { id: Date.now() + Math.random(), kind, text, hint }]);
  }, []);
  const fail = useCallback((error: unknown) => {
    if (error instanceof ApiError) alert("error", `${error.failure.errore}${error.failure.causa ? ": " + error.failure.causa : ""}`, error.failure.rimedio);
    else alert("error", String(error));
  }, [alert]);

  useEffect(() => {
    const onHash = () => { setRoute(parseHash(window.location.hash)); setOpen(false); };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = shortcutTarget({ ctrl: e.ctrlKey || e.metaKey, key: e.key });
      if (target) { e.preventDefault(); window.location.hash = buildHash(target); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const reloadProjects = useCallback(async () => {
    try {
      const body = await client.get<{ progetti: Project[] }>("/api/projects");
      setProjects(body.progetti);
    } catch (error) { fail(error); }
  }, [client, fail]);

  useEffect(() => {
    void reloadProjects();
    client.get<{ campi: { chiave: string; valore: unknown }[] }>("/api/settings/generale")
      .then((body) => {
        const value = (key: string) => body.campi.find((f) => f.chiave === key)?.valore;
        setLangState(normalizeLang(value("general.language")));
        setShell(resolveShell(String(value("general.shell") ?? "auto"), navigator.platform));
        setGeneral({ displayName: String(value("general.display_name") ?? ""), playground: value("general.playground") === true });
      })
      .catch(fail);
    client.get<{ versione: string }>("/api/info").then((b) => setVersion(b.versione)).catch(() => undefined);
  }, [client, fail, reloadProjects]);

  const wanted = route.params.progetto || slug;
  const project = projects.find((p) => p.slug === wanted) ?? projects[0] ?? null;

  const setProject = useCallback((value: string) => { setSlug(value); localStorage.setItem(PROJECT_KEY, value); }, []);
  const setLang = useCallback((value: Lang) => {
    setLangState(value);
    client.put("/api/settings/generale", { valori: { "general.language": value } }).catch(fail);
  }, [client, fail]);

  const navigate = useCallback((path: string[], params: Record<string, string> = {}) => {
    window.location.hash = buildHash(path, params);
  }, []);

  const t = useCallback((key: Parameters<typeof translate>[1], vars?: Record<string, string | number>) => translate(lang, key, vars), [lang]);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);

  const value: AppContext = useMemo(() => ({
    client, lang, setLang, t, route, navigate, projects, reloadProjects, project, setProject, alert, command, setCommand, general, version, shell,
  }), [client, lang, setLang, t, route, navigate, projects, reloadProjects, project, setProject, alert, command, general, version, shell]);

  const page = pageOf(route);
  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => alert("info", t("copied")), () => alert("warning", text));
  const openFolder = () => {
    if (!project) return;
    client.post<{ aperta: boolean; percorso: string }>("/api/open-folder", { percorso: project.root })
      .then((r) => { if (!r.aperta) copy(r.percorso); }, fail);
  };
  const initial = (general.displayName || t("user.name")).slice(0, 1).toUpperCase();

  return (
    <Ctx.Provider value={value}>
      <div className={`shell${collapsed ? " collapsed" : ""}${open ? " open" : ""}`}>
        <a className="skip" href="#contenuto">{t("skip")}</a>
        <aside className="sidebar" aria-label="LIMET2">
          <div className="brand">LIMET2</div>
          <button className="icon" aria-label={t("nav.collapse")} onClick={() => setCollapsed(!collapsed)}>◧</button>
          <label className="label muted" htmlFor="progetto">{t("project.label")}</label>
          <select id="progetto" value={project?.slug ?? ""} onChange={(e) => setProject(e.target.value)} aria-label={t("project.label")}>
            {projects.length === 0 && <option value="">{t("project.none")}</option>}
            {projects.map((p) => <option key={p.slug} value={p.slug}>{p.nome}</option>)}
          </select>
          <button onClick={() => navigate(["nuovo"])}><span className="label">+ {t("project.add")}</span></button>
          <nav className="nav" aria-label="Navigazione">
            {NAV.map((p) => (
              <a key={p} href={buildHash([p], project ? { progetto: project.slug } : {})} aria-current={page === p ? "page" : undefined}>
                <span className="label">{t(`nav.${p}` as const)}</span>
              </a>
            ))}
          </nav>
          <ContextPanel />
          <div className="userfoot">
            <span className="avatar" aria-hidden="true">{initial}</span>
            <span className="label">{general.displayName || t("user.name")} · {version}</span>
            <a href={buildHash(["impostazioni", "generale"])} aria-current={page === "impostazioni" ? "page" : undefined} className="label">{t("nav.impostazioni")}</a>
          </div>
        </aside>
        <header className="topbar">
          <button className="icon only-narrow" aria-label={t("nav.menu")} onClick={() => setOpen(!open)}>☰</button>
          <h1>{t(`nav.${page}` as const)}{project ? ` · ${project.nome}` : ""}</h1>
          {general.playground && <span className="badge">{t("top.playground")}</span>}
          <button className="icon" aria-label={t("top.copy")} disabled={!command} onClick={() => copy(command)}>&gt;_</button>
          <button className="icon" aria-label={t("top.lang")} onClick={() => setLang(lang === "it" ? "en" : "it")}>{lang === "it" ? "IT" : "EN"}</button>
          <button className="icon" aria-label={t("top.folder")} disabled={!project} onClick={openFolder}>📁</button>
          <a className="icon" role="button" aria-label={t("top.help")} href={buildHash(["documentazione"])}>?</a>
        </header>
        <main className="main" id="contenuto">
          <div className="alerts" role="status" aria-live="polite">
            {alerts.map((a) => (
              <div key={a.id} className={`alert ${a.kind}`}>
                <div className="body">{a.text}{a.hint && <div className="muted">{a.hint}</div>}</div>
                <button className="icon" aria-label={t("alerts.close")} onClick={() => setAlerts((l) => l.filter((x) => x.id !== a.id))}>×</button>
              </div>
            ))}
          </div>
          {viewFor(page)}
        </main>
      </div>
    </Ctx.Provider>
  );
}
