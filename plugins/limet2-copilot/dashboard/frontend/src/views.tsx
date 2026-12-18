import type { ReactElement } from "react";
import { useApp } from "./context";
import type { Page } from "./router";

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
export const VIEWS: Partial<Record<Page, () => ReactElement>> = {};

export function viewFor(page: Page): ReactElement {
  const View = VIEWS[page];
  return View ? <View /> : <Soon page={page} />;
}
