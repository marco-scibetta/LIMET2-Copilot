export interface IconDef { paths: string[]; circles?: [number, number, number][] }

/** Line icons on a 24x24 grid, drawn inline so the build needs no external resource. */
export const ICONS = {
  home: { paths: ["M3 11l9-8 9 8", "M5 10v10h5v-6h4v6h5V10"] },
  nuovo: { paths: ["M12 8v8", "M8 12h8"], circles: [[12, 12, 9]] },
  cerca: { paths: ["M20 20l-4-4"], circles: [[11, 11, 7]] },
  artefatti: { paths: ["M6 3h9l4 4v14H6z", "M14 3v5h5", "M9 13h6", "M9 17h6"] },
  integrazioni: { paths: ["M9 3v5", "M15 3v5", "M6 8h12v4a6 6 0 0 1-12 0z", "M12 18v3"] },
  documentazione: { paths: ["M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z", "M5 17a3 3 0 0 1 3-3h11"] },
  manuale: { paths: ["M6 3h12v18H6z", "M9 7h6", "M9 11h6", "M9 15h4"] },
  playground: { paths: ["M4 7h16v10H4z", "M7 4h10", "M7 11l3 3-3 3", "M13 17h4"] },
  altro: { paths: ["M4 7h16", "M4 12h16", "M4 17h16"] },
  impostazioni: { paths: ["M4 6h9", "M17 6h3", "M4 12h3", "M11 12h9", "M4 18h11", "M19 18h1"], circles: [[15, 6, 2], [9, 12, 2], [17, 18, 2]] },
  menu: { paths: ["M4 6h16", "M4 12h16", "M4 18h16"] },
  panel: { paths: ["M4 5h16v14H4z", "M9 5v14"] },
  terminal: { paths: ["M5 8l4 4-4 4", "M12 17h7"] },
  folder: { paths: ["M3 6h6l2 2h10v11H3z"] },
  help: { paths: ["M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7", "M12 17h.01"], circles: [[12, 12, 9]] },
  power: { paths: ["M12 3v8", "M6.3 6.8a8 8 0 1 0 11.4 0"] },
  close: { paths: ["M6 6l12 12", "M18 6L6 18"] },
  check: { paths: ["M5 12l4 4 10-10"] },
} satisfies Record<string, IconDef>;

export type IconName = keyof typeof ICONS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const def: IconDef = ICONS[name];
  return (
    <svg className="icon-svg" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      {def.paths.map((d) => <path key={d} d={d} />)}
      {(def.circles ?? []).map(([cx, cy, r]) => <circle key={`${cx}-${cy}-${r}`} cx={cx} cy={cy} r={r} />)}
    </svg>
  );
}
