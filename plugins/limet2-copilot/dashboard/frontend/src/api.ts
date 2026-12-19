export const TOKEN_KEY = "limet-token";

export interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export interface ApiFailure {
  status: number;
  errore: string;
  causa: string;
  rimedio: string;
}

export class ApiError extends Error {
  constructor(public failure: ApiFailure) {
    super(failure.errore);
  }
}

/** Moves `#t=<token>` from the URL fragment into sessionStorage and returns the fragment to keep. */
export function takeToken(hash: string, store: KeyValueStore): string {
  const match = /^#t=([^&]+)(?:&(.*))?$/.exec(hash);
  if (!match) return hash;
  store.setItem(TOKEN_KEY, decodeURIComponent(match[1]));
  return match[2] ? `#${match[2]}` : "";
}

export function readToken(store: KeyValueStore): string {
  return store.getItem(TOKEN_KEY) ?? "";
}

export function describeFailure(status: number, body: unknown): ApiFailure {
  const obj = body && typeof body === "object" ? (body as Record<string, unknown>) : {};
  const text = (v: unknown, fallback: string) => (typeof v === "string" && v ? v : fallback);
  return {
    status,
    errore: text(obj.errore, `HTTP ${status}`),
    causa: text(obj.causa, ""),
    rimedio: text(obj.rimedio, status === 401 ? "Esegui di nuovo /limet2-copilot:limet-dashboard: il browser si apre da solo con la sessione valida" : ""),
  };
}

type Fetcher = (input: string, init?: RequestInit) => Promise<Response>;

export function createClient(store: KeyValueStore, fetcher: Fetcher = (i, n) => fetch(i, n)) {
  async function call<T>(method: string, path: string, body?: unknown, asText = false): Promise<T> {
    const headers: Record<string, string> = { "X-Limet-Token": readToken(store) };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    let response: Response;
    try {
      response = await fetcher(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    } catch (error) {
      throw new ApiError({ status: 0, errore: "Dashboard non raggiungibile", causa: String(error), rimedio: "Riavvia la dashboard con limet-dashboard" });
    }
    if (asText && response.ok) return (await response.text()) as T;
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    if (!response.ok) throw new ApiError(describeFailure(response.status, payload));
    return payload as T;
  }
  return {
    get: <T>(path: string) => call<T>("GET", path),
    getText: (path: string) => call<string>("GET", path, undefined, true),
    post: <T>(path: string, body?: unknown) => call<T>("POST", path, body ?? {}),
    put: <T>(path: string, body: unknown) => call<T>("PUT", path, body),
    del: <T>(path: string) => call<T>("DELETE", path),
  };
}

export type Client = ReturnType<typeof createClient>;
