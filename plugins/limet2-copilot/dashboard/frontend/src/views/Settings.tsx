import { useCallback, useEffect, useState } from "react";
import { useApp } from "../context";
import { changeCount, changeSet, detectDrafts, envOverrides, isLoginEnv, type DetectAnswer, groupByArea, type Field, hasTest, isProjectSection, needsReindex, needsRestart, fieldProblems, type SaveAnswer, secretOwner, showValue, TABS, type Tab, tabOf, toDraft } from "../settings";
import { settingAnchor } from "../docs";
import { HelpLink } from "./Docs";

type Drafts = Record<string, string | boolean>;
interface Section { campi: Field[]; cartella_dati?: { valore: string; origine: string } }
interface TestAnswer { ok: boolean; disponibile?: boolean; messaggio?: string; risultati: { id: string; stato: string; causa: string; rimedio: string }[] }
interface Backup { id: string; creato: string; byte: number }

function useFail() {
  const { alert } = useApp();
  return (e: unknown) => alert("error", (e as Error).message, (e as { failure?: { rimedio?: string } })?.failure?.rimedio);
}

function Preview({ answer }: { answer: SaveAnswer }) {
  const { t } = useApp();
  return (
    <div className="card" role="status">
      <h3>{answer.scritto ? t("cfg.saved") : t("cfg.preview")}</h3>
      {answer.differenze.length === 0 && <p className="muted">{t("cfg.nochange")}</p>}
      <ul>{answer.differenze.map((d) => <li key={d.chiave}><code>{d.chiave}</code>: {showValue(d.prima)} → <strong>{showValue(d.dopo)}</strong></li>)}</ul>
      {answer.scritto && answer.backup && <p className="muted">{t("cfg.backup", { id: answer.backup })}</p>}
      {needsRestart(answer) && <p className="warn">{t("cfg.restart", { keys: answer.riavvio.join(", ") })}</p>}
      {needsReindex(answer) && <p className="warn">{t("cfg.reindex")}</p>}
      {answer.avvisi.filter((a) => !a.includes("Re-index force")).map((a) => <p key={a} className="warn">{a}</p>)}
    </div>
  );
}

function SecretRow({ field, slug, onChange }: { field: Field; slug: string; onChange: () => void }) {
  const { t, client, alert } = useApp();
  const fail = useFail();
  const [text, setText] = useState("");
  const owner = secretOwner(field.chiave, slug);
  const save = () => client.put(`/api/secrets/${encodeURIComponent(owner)}`, { valore: text }).then(() => { setText(""); alert("info", t("cfg.secret.saved")); onChange(); }, fail);
  const remove = () => client.del(`/api/secrets/${encodeURIComponent(owner)}`).then(() => { alert("info", t("cfg.secret.removed")); onChange(); }, fail);
  return (
    <div className="field">
      <label htmlFor={field.chiave}><code>{field.chiave}</code></label> <HelpLink page="impostazioni" anchor={settingAnchor(field.chiave)} />
      <p className="muted">{field.impostato ? t("cfg.secret.set", { when: field.aggiornato_il ?? "—" }) : t("cfg.secret.unset")}</p>
      <input id={field.chiave} type="password" autoComplete="new-password" value={text} placeholder={t("cfg.secret.placeholder")} onChange={(e) => setText(e.target.value)} />
      <button disabled={!text} onClick={save}>{t("cfg.secret.save")}</button>
      <button disabled={!field.impostato} onClick={remove}>{t("cfg.secret.remove")}</button>
    </div>
  );
}

function SectionForm({ tab }: { tab: Tab }) {
  const { t, client, project, reloadGeneral, alert } = useApp();
  const fail = useFail();
  const [data, setData] = useState<Section | null>(null);
  const [drafts, setDrafts] = useState<Drafts>({});
  const [answer, setAnswer] = useState<SaveAnswer | null>(null);
  const [test, setTest] = useState<TestAnswer | null>(null);
  const [problems, setProblems] = useState<Record<string, string>>({});
  const slug = project?.slug;
  const scoped = isProjectSection(tab);
  const query = scoped && slug ? `?project=${encodeURIComponent(slug)}` : "";

  const load = useCallback(() => {
    setAnswer(null); setTest(null); setProblems({});
    if (scoped && !slug) { setData(null); return; }
    client.get<Section>(`/api/settings/${tab}${query}`).then((d) => {
      setData(d);
      setDrafts(Object.fromEntries(d.campi.filter((f) => !f.segreto).map((f) => [f.chiave, toDraft(f.tipo, f.valore)])));
    }, fail);
  }, [client, tab, query, scoped, slug]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { load(); }, [load]);

  if (scoped && !slug) return <p className="muted">{t("cfg.needProject")}</p>;
  if (!data) return null;
  const fields = data.campi;
  const { values, invalid } = changeSet(fields, drafts);
  const send = (dry: boolean) => client.put<SaveAnswer>(`/api/settings/${tab}${query}${query ? "&" : "?"}dry_run=${dry ? 1 : 0}`, { valori: values })
    .then((a) => { setAnswer(a); setProblems({}); if (!dry) { load2(a); if (tab === "generale") void reloadGeneral(); } }, (e) => {
      const failure = (e as { failure?: { errore?: string; causa?: string } }).failure;
      const found = failure?.errore === "Valori non validi" ? fieldProblems(failure.causa ?? "", Object.keys(values)) : {};
      if (Object.keys(found).length > 0) setProblems(found); else fail(e);
    });
  const load2 = (a: SaveAnswer) => { client.get<Section>(`/api/settings/${tab}${query}`).then((d) => { setData(d); setAnswer(a); }, fail); };
  const detect = () => client.get<DetectAnswer>(`/api/vcs/detect${query}`).then((a) => {
    const found = detectDrafts(a, fields);
    if (Object.keys(found).length === 0) { alert("info", t("cfg.detect.none")); return; }
    setDrafts({ ...drafts, ...found }); setAnswer(null); alert("info", t("cfg.detect.done"));
  }, fail);
  const count = changeCount({ values, invalid });
  const overrides = envOverrides(fields);
  const set = (key: string, value: string | boolean) => {
    setDrafts({ ...drafts, [key]: value }); setAnswer(null);
    if (problems[key]) setProblems(Object.fromEntries(Object.entries(problems).filter(([k]) => k !== key)));
  };

  return (
    <div>
      {overrides.length > 0 && <p className="warn">{t("cfg.env", { keys: overrides.map((f) => f.variabile).join(", ") })}</p>}
      {data.cartella_dati && <p className="muted">{t("cfg.datafolder")}: <code>{data.cartella_dati.valore}</code> ({data.cartella_dati.origine})</p>}
      {groupByArea(fields).map((g) => (
        <fieldset className="group" key={g.area}>
          {g.area && <legend>{g.area}</legend>}
          <div className="field-grid">
            {g.campi.map((f) => f.segreto
              ? <SecretRow key={f.chiave} field={f} slug={slug ?? ""} onChange={load} />
              : (
                <div className={`field${f.tipo === "list[str]" ? " wide" : ""}`} key={f.chiave}>
                  <label htmlFor={f.chiave}><code>{f.chiave}</code></label> <HelpLink page="impostazioni" anchor={settingAnchor(f.chiave)} />
                  {f.tipo === "bool"
                    ? <input id={f.chiave} type="checkbox" checked={drafts[f.chiave] === true} disabled={f.sola_lettura} onChange={(e) => set(f.chiave, e.target.checked)} />
                    : f.tipo === "list[str]"
                      ? <textarea id={f.chiave} rows={3} value={String(drafts[f.chiave] ?? "")} disabled={f.sola_lettura} onChange={(e) => set(f.chiave, e.target.value)} />
                      : <input id={f.chiave} type={f.tipo === "int" ? "number" : "text"} value={String(drafts[f.chiave] ?? "")} disabled={f.sola_lettura} onChange={(e) => set(f.chiave, e.target.value)} />}
                  <span className="muted hint">{t("cfg.origin")}: {f.origine}{f.riavvio ? ` · ${t("cfg.needsRestart")}` : ""}{f.sola_lettura ? ` · ${t("cfg.readonly")}` : ""} · {t("cfg.default")}: {showValue(f.predefinito)}</span>
                  {invalid.includes(f.chiave) && <span className="warn" role="alert"> {t("cfg.invalid")}</span>}
                  {problems[f.chiave] && <span className="warn" role="alert"> {problems[f.chiave]}</span>}
                  {f.chiave === "vcs.token_env" && isLoginEnv(String(drafts[f.chiave] ?? "")) && <span className="warn" role="alert"> {t("cfg.tokenenv.login", { name: String(drafts[f.chiave]).trim() })}</span>}
                </div>
              ))}
          </div>
        </fieldset>
      ))}
      {answer && <Preview answer={answer} />}
      {test && (
        <div className="card" role="status">
          {test.messaggio && <p className="muted">{test.messaggio}</p>}
          <ul>{test.risultati.map((r) => <li key={r.id}><span className={`dot ${r.stato}`} aria-hidden="true" /> {r.id}: {r.causa}{r.rimedio && r.stato !== "ok" ? ` — ${r.rimedio}` : ""}</li>)}</ul>
        </div>
      )}
      <div className="savebar" role="group" aria-label={t("cfg.save")}>
        <span className={count > 0 ? "warn" : "muted"} aria-live="polite">{count > 0 ? t("cfg.changes", { n: count }) : t("cfg.changes.none")}</span>
        <span className="spacer" />
        {tab === "repository" && <button onClick={() => void detect()}>{t("cfg.detect")}</button>}
        {hasTest(tab) && <button onClick={() => client.post<TestAnswer>(`/api/settings/${tab}/test${query}`).then(setTest, fail)}>{t("cfg.test")}</button>}
        <button disabled={count === 0} onClick={() => { setDrafts(Object.fromEntries(fields.filter((f) => !f.segreto).map((f) => [f.chiave, toDraft(f.tipo, f.valore)]))); setAnswer(null); }}>{t("cfg.discard")}</button>
        <button disabled={invalid.length > 0 || Object.keys(values).length === 0} onClick={() => void send(true)}>{t("cfg.preview.btn")}</button>
        <button className="primary" disabled={invalid.length > 0 || Object.keys(values).length === 0} onClick={() => void send(false)}>{t("cfg.save")}</button>
      </div>
    </div>
  );
}

function ConfigTools() {  const { t, client, alert } = useApp();
  const fail = useFail();
  const [yaml, setYaml] = useState("");
  const [diff, setDiff] = useState<SaveAnswer | null>(null);
  const [backups, setBackups] = useState<Backup[]>([]);
  const [exported, setExported] = useState("");
  const loadBackups = useCallback(() => client.get<{ backup: Backup[] }>("/api/backups").then((b) => setBackups(b.backup), fail), [client]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { void loadBackups(); }, [loadBackups]);

  const preview = (confirm: boolean) => client.post<{ differenze: SaveAnswer["differenze"]; scritto: boolean }>("/api/config/import", { yaml, conferma: confirm })
    .then((a) => { setDiff({ differenze: a.differenze, scritto: a.scritto, backup: null, riavvio: [], avvisi: [] }); if (a.scritto) { alert("info", t("cfg.imported")); void loadBackups(); } }, fail);
  const restore = (id: string) => client.post<{ ripristinato: string }>(`/api/backups/${encodeURIComponent(id)}/restore`).then(() => { alert("info", t("cfg.restored", { id })); void loadBackups(); }, fail);

  return (
    <div>
      <div className="card">
        <h2>{t("cfg.export")}</h2>
        <button onClick={() => client.getText("/api/config/export").then(setExported, fail)}>{t("cfg.export.btn")}</button>
        {exported && <pre className="mono">{exported}</pre>}
      </div>
      <div className="card">
        <h2>{t("cfg.import")}</h2>
        <textarea aria-label={t("cfg.import")} rows={6} value={yaml} onChange={(e) => { setYaml(e.target.value); setDiff(null); }} />
        <div className="quick">
          <button disabled={!yaml.trim()} onClick={() => void preview(false)}>{t("cfg.preview.btn")}</button>
          <button disabled={!yaml.trim() || !diff || diff.differenze.length === 0 || diff.scritto} onClick={() => void preview(true)}>{t("cfg.import.confirm")}</button>
        </div>
        {diff && <Preview answer={diff} />}
      </div>
      <div className="card">
        <h2>{t("cfg.backups")}</h2>
        {backups.length === 0 && <p className="muted">{t("cfg.backups.none")}</p>}
        <ul>{backups.map((b) => <li key={b.id}><code>{b.id}</code> · {b.creato} <button onClick={() => void restore(b.id)}>{t("cfg.restore")}</button></li>)}</ul>
      </div>
    </div>
  );
}

/** UI-16: every section is generated from the schema the server returns (CFG-01…CFG-08). */
export default function Settings() {
  const { t, route, project } = useApp();
  const tab = tabOf(route.path);
  return (
    <section className="settings">
      <nav className="sidenav" aria-label={t("cfg.nav")}>
        {TABS.map((s) => (
          <a key={s} href={`#/impostazioni/${s}${project ? `?progetto=${encodeURIComponent(project.slug)}` : ""}`} aria-current={s === tab ? "page" : undefined}>{t(`cfg.tab.${s}` as "cfg.tab.generale")}</a>
        ))}
      </nav>
      <div className="settings-main">
        {tab === "configurazione" ? <ConfigTools /> : <SectionForm key={tab + (project?.slug ?? "")} tab={tab} />}
      </div>
    </section>
  );
}
