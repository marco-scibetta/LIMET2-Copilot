import { createContext, useContext } from "react";
import type { Client } from "./api";
import type { Shell } from "./commands";
import type { Key, Lang } from "./i18n";
import type { Route } from "./router";

export interface Project {
  slug: string;
  nome: string;
  root: string;
  root_esiste: boolean;
  docs: string[];
  collegati: string[];
  analyze: boolean;
  collection: string;
  chunk: number | null;
}

export interface Alert {
  id: number;
  kind: "info" | "warning" | "error";
  text: string;
  hint?: string;
}

export interface General {
  displayName: string;
  playground: boolean;
}

export interface AppContext {
  client: Client;
  lang: Lang;
  setLang(lang: Lang): void;
  t(key: Key, vars?: Record<string, string | number>): string;
  route: Route;
  navigate(path: string[], params?: Record<string, string>): void;
  projects: Project[];
  reloadProjects(): Promise<void>;
  reloadGeneral(): Promise<void>;
  project: Project | null;
  setProject(slug: string): void;
  alert(kind: Alert["kind"], text: string, hint?: string): void;
  command: string;
  setCommand(value: string): void;
  general: General;
  version: string;
  shell: Shell;
}

export const Ctx = createContext<AppContext | null>(null);

export function useApp(): AppContext {
  const value = useContext(Ctx);
  if (!value) throw new Error("useApp outside provider");
  return value;
}
