import { useApp } from "../context";
import { DOC_PAGES, docsHref, type DocPage } from "../docs";

/** The "?" next to a setting or a check: opens the matching guide entry in a new tab. */
export function HelpLink({ page, anchor }: { page: DocPage; anchor: string }) {
  const { t, lang } = useApp();
  return <a className="help" href={docsHref(lang, page, anchor)} target="_blank" rel="noopener" title={t("doc.help")} aria-label={t("doc.help")}>?</a>;
}

export default function Docs() {
  const { t, lang } = useApp();
  return (
    <div className="card">
      <h2>{t("nav.documentazione")}</h2>
      <p className="muted">{t("doc.intro")}</p>
      <ul className="doc-list">
        {DOC_PAGES.map((p) => (
          <li key={p}><a href={docsHref(lang, p)} target="_blank" rel="noopener">{t(`doc.page.${p}` as "doc.page.faq")}</a></li>
        ))}
      </ul>
    </div>
  );
}
