export type Lang = "it" | "en";

const it = {
  "nav.home": "Home",
  "nav.nuovo": "Nuovo",
  "nav.cerca": "Cerca",
  "nav.artefatti": "Artefatti",
  "nav.integrazioni": "Integrazioni",
  "nav.documentazione": "Documentazione",
  "nav.altro": "Altro",
  "nav.impostazioni": "Impostazioni",
  "nav.collapse": "Comprimi o espandi la barra laterale",
  "nav.menu": "Apri il menu",
  "project.label": "Progetto",
  "project.none": "Nessun progetto registrato",
  "project.add": "Aggiungi progetto",
  "top.copy": "Copia il comando del contesto",
  "top.lang": "Cambia lingua",
  "top.folder": "Apri la cartella del progetto",
  "top.help": "Guida della pagina",
  "top.playground": "PLAYGROUND",
  "user.menu": "Menu utente",
  "user.name": "Utente",
  "user.about": "Informazioni",
  "alerts.close": "Chiudi l'avviso",
  "alerts.unreachable": "Dashboard non raggiungibile",
  "page.soon": "Questa vista arriva nelle prossime attività della modifica.",
  "copied": "Copiato negli appunti",
  "version": "Versione",
  "doc.open": "Apri la documentazione",
  "doc.missing": "Le guide HTML arrivano con la modifica 0007.",
  "skip": "Vai al contenuto",
} as const;

export type Key = keyof typeof it;
export type Dictionary = Record<Key, string>;

const en: Dictionary = {
  "nav.home": "Home",
  "nav.nuovo": "New",
  "nav.cerca": "Search",
  "nav.artefatti": "Artifacts",
  "nav.integrazioni": "Integrations",
  "nav.documentazione": "Documentation",
  "nav.altro": "More",
  "nav.impostazioni": "Settings",
  "nav.collapse": "Collapse or expand the sidebar",
  "nav.menu": "Open the menu",
  "project.label": "Project",
  "project.none": "No project registered",
  "project.add": "Add project",
  "top.copy": "Copy the context command",
  "top.lang": "Switch language",
  "top.folder": "Open the project folder",
  "top.help": "Page help",
  "top.playground": "PLAYGROUND",
  "user.menu": "User menu",
  "user.name": "User",
  "user.about": "About",
  "alerts.close": "Dismiss the alert",
  "alerts.unreachable": "Dashboard unreachable",
  "page.soon": "This view arrives in the next tasks of the change.",
  "copied": "Copied to the clipboard",
  "version": "Version",
  "doc.open": "Open the documentation",
  "doc.missing": "The HTML guides arrive with change 0007.",
  "skip": "Skip to content",
};

export const DICTIONARIES: Record<Lang, Dictionary> = { it: it as Dictionary, en };

export function normalizeLang(value: unknown): Lang {
  return value === "en" ? "en" : "it";
}

export function translate(lang: Lang, key: Key, vars: Record<string, string | number> = {}): string {
  const text = DICTIONARIES[lang][key] ?? DICTIONARIES.it[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? `{${name}}`));
}
