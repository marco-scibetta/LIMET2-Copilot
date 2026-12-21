import { useCallback, useEffect, useMemo, useState } from "react";
import { createClient, ApiError } from "./api";
import { Ctx, type Alert, type AppContext, type General, type Project } from "./context";
import { resolveShell, type Shell } from "./commands";
import { Icon, type IconName } from "./icons";
import { addToast, chips, type Chip, type Toast } from "./shellui";
import type { DoctorReport } from "./artifacts";
import type { Job } from "./ops";
import Palette from "./views/Palette";
import Toasts from "./views/Toasts";
import { normalizeLang, translate, type Lang } from "./i18n";
import { buildHash, languageHash, pageHash, pageOf, parseHash, projectHash, shortcutTarget, NAV_PAGES, type Route } from "./router";
import { viewFor } from "./views";
import { viewHelp } from "./docs";

const PROJECT_KEY = "limet-project";
const NAV = NAV_PAGES;

export default function App({ client }: { client: ReturnType<typeof createClient> }) {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const [lang, setLangState] = useState<Lang>("it");
  const [projects, setProjects] = useState<Project[]>([]);
  const [slug, setSlug] = useState<string>(() => localStorage.getItem(PROJECT_KEY) ?? "");
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [report, setReport] = useState<DoctorReport | null>(null);
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [command, setCommand] = useState("");
  const [general, setGeneral] = useState<General>({ displayName: "", playground: false });
  const [version, setVersion] = useState("");
  const [shell, setShell] = useState<Shell>(() => resolveShell("auto", navigator.platform));
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);

  const alert = useCallback((kind: Alert["kind"], text: string, hint?: string) => {
    setToasts((list) => addToast(list, { kind, text, hint }, Date.now(), Date.now() + Math.random()));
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
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPaletteOpen(true); return; }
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

  const reloadGeneral = useCallback(async () => {
    try {
      const body = await client.get<{ campi: { chiave: string; valore: unknown }[] }>("/api/settings/generale");
      const value = (key: string) => body.campi.find((f) => f.chiave === key)?.valore;
      setLangState(normalizeLang(value("general.language")));
      setShell(resolveShell(String(value("general.shell") ?? "auto"), navigator.platform));
      setGeneral({ displayName: String(value("general.display_name") ?? ""), playground: value("general.playground") === true });
    } catch (error) { fail(error); }
  }, [client, fail]);

  useEffect(() => {
    void reloadProjects();
    void reloadGeneral();
    client.get<{ versione: string }>("/api/info").then((b) => setVersion(b.versione)).catch(() => undefined);
  }, [client, reloadProjects, reloadGeneral]);

  useEffect(() => {
    let live = true;
    const pull = () => {
      client.get<DoctorReport>("/api/doctor").then((r) => live && setReport(r), () => live && setReport(null));
      client.get<{ job: Job[] }>("/api/jobs").then((b) => live && setJobs(b.job), () => live && setJobs(null));
    };
    pull();
    const timer = window.setInterval(pull, 15000);
    return () => { live = false; window.clearInterval(timer); };
  }, [client]);

  const wanted = route.params.progetto || slug;
  const project = projects.find((p) => p.slug === wanted) ?? projects[0] ?? null;

  const setProject = useCallback((value: string) => {
    setSlug(value);
    localStorage.setItem(PROJECT_KEY, value);
    window.location.hash = projectHash(route, value);
  }, [route]);
  const setLang = useCallback((value: Lang) => {
    setLangState(value);
    if (
      (route.path[0] === "documentazione" && route.path[1] === "guide")
      || route.path[0] === "manuale"
    ) {
      window.location.hash = languageHash(route, value);
    }
    client.put("/api/settings/generale", { valori: { "general.language": value } }).catch(fail);
  }, [client, fail, route]);

  const navigate = useCallback((path: string[], params: Record<string, string> = {}) => {
    window.location.hash = buildHash(path, params);
  }, []);

  const t = useCallback((key: Parameters<typeof translate>[1], vars?: Record<string, string | number>) => translate(lang, key, vars), [lang]);

  useEffect(() => { document.documentElement.lang = lang; }, [lang]);

  const value: AppContext = useMemo(() => ({
    client, lang, setLang, t, route, navigate, projects, reloadProjects, reloadGeneral, project, setProject, alert, command, setCommand, general, version, shell,
  }), [client, lang, setLang, t, route, navigate, projects, reloadProjects, reloadGeneral, project, setProject, alert, command, general, version, shell]);

  const page = pageOf(route);
  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => alert("info", t("copied")), () => alert("warning", text));
  const openFolder = () => {
    if (!project) return;
    client.post<{ aperta: boolean; percorso: string }>("/api/open-folder", { percorso: project.root })
      .then((r) => { if (!r.aperta) copy(r.percorso); }, fail);
  };
  const shutdown = () => {
    if (!window.confirm(t("top.shutdown.confirm"))) return;
    client.post("/api/shutdown", {}).then(() => { window.close(); document.body.innerHTML = ""; document.body.textContent = t("top.shutdown.done"); }, fail);
  };
  const initial = (general.displayName || t("user.name")).slice(0, 1).toUpperCase();

  return (
    <Ctx.Provider value={value}>
      <div className={`shell${collapsed ? " collapsed" : ""}${open ? " open" : ""}`}>
        <a className="skip" href="#contenuto">{t("skip")}</a>
        <aside className="sidebar" aria-label="LIMET2">
          <div className="brand"><span className="brand-mark" aria-hidden="true">L2</span><span className="label">LIMET2</span></div>
          <nav className="nav" aria-label="Navigazione">
            {NAV.map((p) => (
              <a key={p} href={pageHash(p, project?.slug ?? "", lang)} aria-current={page === p ? "page" : undefined} title={t(`nav.${p}` as const)}>
                <Icon name={p as IconName} /><span className="label">{t(`nav.${p}` as const)}</span>
              </a>
            ))}
          </nav>
          <div className="userfoot">
            <span className="avatar" aria-hidden="true">{initial}</span>
            <span className="label who">{general.displayName || t("user.name")}<span className="muted"> {version}</span></span>
            <a className="label" href={buildHash(["impostazioni", "generale"])} aria-current={page === "impostazioni" ? "page" : undefined} aria-label={t("nav.impostazioni")} title={t("nav.impostazioni")}><Icon name="impostazioni" /></a>
          </div>
          <button className="icon collapse" aria-label={t("nav.collapse")} aria-pressed={collapsed} onClick={() => setCollapsed(!collapsed)}><Icon name="panel" /></button>
        </aside>
        <header className="topbar">
          <button className="icon only-narrow" aria-label={t("nav.menu")} onClick={() => setOpen(!open)}><Icon name="menu" /></button>
          <h1>{t(`nav.${page}` as const)}</h1>
          <select id="progetto" className="project-select" value={project?.slug ?? ""} onChange={(e) => setProject(e.target.value)} aria-label={t("top.project")}>
            {projects.length === 0 && <option value="">{t("project.none")}</option>}
            {projects.map((p) => <option key={p.slug} value={p.slug}>{p.nome}</option>)}
          </select>
          <button className="add-project" onClick={() => navigate(["nuovo"])} title={t("project.add")}>+ <span className="label">{t("project.add")}</span></button>
          <div className="chips" role="group" aria-label="Status">
            {chips(report, jobs).map((c) => <StatusChip key={c.key} chip={c} t={t} />)}
          </div>
          <span className="spacer" />
          {general.playground && <span className="badge">{t("top.playground")}</span>}
          <button className="icon" aria-label={t("top.palette")} title={t("top.palette")} onClick={() => setPaletteOpen(true)}><Icon name="cerca" /></button>
          <button className="icon" aria-label={t("top.copy")} title={command ? t("top.copy") : t("top.copy.off")} disabled={!command} onClick={() => copy(command)}><Icon name="terminal" /></button>
          <button className="icon" aria-label={t("top.lang")} title={t("top.lang")} onClick={() => setLang(lang === "it" ? "en" : "it")}>{lang === "it" ? "IT" : "EN"}</button>
          <button className="icon" aria-label={t("top.folder")} title={project ? t("top.folder") : t("top.folder.off")} disabled={!project} onClick={openFolder}><Icon name="folder" /></button>
          <a className="icon" role="button" aria-label={t("top.help")} title={t("top.help")} href={viewHelp(lang, page, route.path[1] ?? "")}><Icon name="help" /></a>
          <button className="icon danger" aria-label={t("top.shutdown")} title={t("top.shutdown")} onClick={shutdown}><Icon name="power" /></button>
        </header>
        <main className="main" id="contenuto">
          {viewFor(page)}
        </main>
        <Toasts toasts={toasts} setToasts={setToasts} />
        {paletteOpen && <Palette onClose={() => setPaletteOpen(false)} />}
      </div>
    </Ctx.Provider>
  );
}

function StatusChip({ chip, t }: { chip: Chip; t: AppContext["t"] }) {
  const name = t(`chip.${chip.key}` as "chip.qdrant");
  const state = chip.key === "jobs" ? `${chip.count}` : t(`chip.level.${chip.level}` as "chip.level.ok");
  const title = [name, state, chip.cause].filter(Boolean).join(" · ");
  return (
    <a className={`chip ${chip.level}`} href={chip.href} title={title} aria-label={title}>
      <span className={`dot ${chip.level}`} aria-hidden="true" />{name}{chip.key === "jobs" ? ` ${chip.count}` : ""}
    </a>
  );
}