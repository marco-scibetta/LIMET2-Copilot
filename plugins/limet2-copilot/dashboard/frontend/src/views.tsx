import type { ReactElement } from "react";
import { useApp } from "./context";
import type { Page } from "./router";
import Artifacts from "./views/Artifacts";
import Docs from "./views/Docs";
import Integrations from "./views/Integrations";
import Home from "./views/Home";
import Manual from "./views/Manual";
import New from "./views/New";
import Other from "./views/Other";
import Playground from "./views/Playground";
import Settings from "./views/Settings";
import Search from "./views/Search";

function Soon({ page }: { page: Page }) {
  const { t } = useApp();
  return (
    <div className="card">
      <h2>{t(`nav.${page}` as const)}</h2>
      <p className="muted">{t("page.soon")}</p>
    </div>
  );
}

/** Views are plugged in here by the later frontend tasks. */
export const VIEWS: Partial<Record<Page, () => ReactElement>> = { home: Home, nuovo: New, cerca: Search, artefatti: Artifacts, integrazioni: Integrations, altro: Other, documentazione: Docs, manuale: Manual, playground: Playground, impostazioni: Settings };

export function viewFor(page: Page): ReactElement {
  const View = VIEWS[page];
  return View ? <View /> : <Soon page={page} />;
}
