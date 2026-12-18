import type { ReactElement } from "react";
import { useApp } from "./context";
import type { Page } from "./router";
import Artifacts from "./views/Artifacts";
import Home from "./views/Home";
import New from "./views/New";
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
export const VIEWS: Partial<Record<Page, () => ReactElement>> = { home: Home, nuovo: New, cerca: Search, artefatti: Artifacts };

export function viewFor(page: Page): ReactElement {
  const View = VIEWS[page];
  return View ? <View /> : <Soon page={page} />;
}
