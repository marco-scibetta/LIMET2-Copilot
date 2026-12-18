import { useEffect, useState } from "react";
import { useApp } from "../context";
import { Icon } from "../icons";
import { dismissToast, expireToasts, nextExpiry, type Toast } from "../shellui";

/** Notifications at the bottom right: they never push the page content. */
export default function Toasts({ toasts, setToasts }: { toasts: Toast[]; setToasts: (fn: (list: Toast[]) => Toast[]) => void }) {
  const { t } = useApp();
  const [, tick] = useState(0);

  useEffect(() => {
    const wait = nextExpiry(toasts, Date.now());
    if (wait === null) return;
    const timer = window.setTimeout(() => { setToasts((list) => expireToasts(list, Date.now())); tick((n) => n + 1); }, wait + 20);
    return () => window.clearTimeout(timer);
  }, [toasts, setToasts]);

  return (
    <div className="toasts" role="region" aria-label={t("toast.region")} aria-live="polite">
      {toasts.map((a) => (
        <div key={a.id} className={`toast ${a.kind}`} role={a.kind === "error" ? "alert" : "status"}>
          <div className="body">{a.text}{a.hint && <div className="muted">{a.hint}</div>}</div>
          <button className="icon" aria-label={t("alerts.close")} onClick={() => setToasts((list) => dismissToast(list, a.id))}><Icon name="close" size={14} /></button>
        </div>
      ))}
    </div>
  );
}
