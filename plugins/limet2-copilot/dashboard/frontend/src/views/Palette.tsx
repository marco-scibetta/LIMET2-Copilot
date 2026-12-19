import { useEffect, useMemo, useRef, useState } from "react";
import { useApp } from "../context";
import { filterEntries, stepIndex, type Entry } from "../shellui";

const PAGES_IN_PALETTE = ["home", "nuovo", "cerca", "artefatti", "integrazioni", "altro", "documentazione", "impostazioni"] as const;

/** Ctrl+K: one search box over pages, projects and common actions. */
export default function Palette({ onClose }: { onClose: () => void }) {
  const { t, projects, project, navigate, setProject } = useApp();
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const before = useRef<Element | null>(null);

  const entries = useMemo<Entry[]>(() => {
    const params: Record<string, string> = project ? { progetto: project.slug } : {};
    return [
      ...PAGES_IN_PALETTE.map((p): Entry => ({ id: `page:${p}`, label: t(`nav.${p}` as const), group: "page", path: p === "impostazioni" ? [p, "generale"] : [p], params })),
      ...projects.map((p): Entry => ({ id: `project:${p.slug}`, label: p.nome, group: "project", project: p.slug })),
      { id: "act:reindex", label: t("palette.act.reindex"), group: "action", path: ["altro", "reindex"], params },
      { id: "act:doctor", label: t("palette.act.doctor"), group: "action", path: ["altro", "diagnostica"], params },
      { id: "act:jobs", label: t("palette.act.jobs"), group: "action", path: ["altro", "job"], params },
      { id: "act:settings", label: t("palette.act.settings"), group: "action", path: ["impostazioni", "generale"] },
    ];
  }, [t, projects, project]);

  const shown = useMemo(() => filterEntries(entries, query), [entries, query]);
  const current = shown.length ? Math.min(index, shown.length - 1) : -1;

  useEffect(() => { before.current = document.activeElement; input.current?.focus(); return () => { (before.current as HTMLElement | null)?.focus?.(); }; }, []);

  const choose = (e: Entry | undefined) => {
    if (!e) return;
    if (e.project) { setProject(e.project); navigate(["home"], { progetto: e.project }); } else if (e.path) navigate(e.path, e.params);
    onClose();
  };

  const onKey = (ev: React.KeyboardEvent) => {
    if (ev.key === "Escape") { ev.preventDefault(); onClose(); }
    else if (ev.key === "ArrowDown") { ev.preventDefault(); setIndex(stepIndex(current, shown.length, 1)); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); setIndex(stepIndex(current, shown.length, -1)); }
    else if (ev.key === "Enter") { ev.preventDefault(); choose(shown[current]); }
  };

  return (
    <div className="palette-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="palette" role="dialog" aria-modal="true" aria-label={t("palette.title")} onKeyDown={onKey}>
        <input ref={input} role="combobox" aria-expanded="true" aria-controls="palette-list" aria-activedescendant={current >= 0 ? `pal-${current}` : undefined}
          value={query} placeholder={t("palette.placeholder")} aria-label={t("palette.placeholder")} onChange={(e) => { setQuery(e.target.value); setIndex(0); }} />
        <ul id="palette-list" role="listbox">
          {shown.length === 0 && <li className="muted palette-empty">{t("palette.empty")}</li>}
          {shown.map((e, i) => (
            <li key={e.id} id={`pal-${i}`} role="option" aria-selected={i === current} onMouseEnter={() => setIndex(i)} onClick={() => choose(e)}>
              <span>{e.label}</span>
              <span className="muted">{t(`palette.group.${e.group}` as "palette.group.page")}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
