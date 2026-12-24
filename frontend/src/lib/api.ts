import { getCurrentLang, translate } from "@/lib/i18n";

const API_BASE = "/api/v1";
const USER_KEY = "crm.uid";

// The access token lives in memory only; the refresh token is an HttpOnly cookie scripts cannot read.
let accessToken: string | null = null;

export interface FieldProblem {
  field: string;
  message_en: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    public messageEn: string,
    public messageKm?: string,
    public details?: unknown
  ) {
    super(messageEn);
  }
  get fields(): FieldProblem[] {
    return Array.isArray(this.details) ? (this.details as FieldProblem[]) : [];
  }
}

/** The message in the interface language. */
export function errorText(e: unknown): string {
  const lang = getCurrentLang();
  if (!(e instanceof ApiError)) return translate("Something went wrong", lang);
  if (lang === "en") return e.messageEn;
  const own = translate(e.messageEn, "km");
  return own !== e.messageEn ? own : e.messageKm || e.messageEn;
}

export function hasSession(): boolean {
  return typeof window !== "undefined" && !!localStorage.getItem(USER_KEY);
}

export function startSession(token: string, userId: string) {
  accessToken = token;
  localStorage.setItem(USER_KEY, userId);
}

export function endSession() {
  accessToken = null;
  localStorage.removeItem(USER_KEY);
}

/** Proves to the server that the request comes from this site: other sites cannot read the cookie. */
function csrfToken(): string {
  return /(?:^|; )(?:__Host-)?crm_csrf=([^;]+)/.exec(document.cookie)?.[1] ?? "";
}

const PENDING_KEY = "crm.refreshing";
let refreshing: Promise<boolean> | null = null;

/** Each refresh cookie works once, so tabs take turns: reusing one would end the session as stolen. */
function refresh(): Promise<boolean> {
  refreshing ??= (async () => {
    const uid = localStorage.getItem(USER_KEY);
    if (!uid) return false;
    const run = async () => {
      // A reload may interrupt a refresh: keepalive lets it finish, and the next page gives its cookie time to arrive.
      const wait = Number(localStorage.getItem(PENDING_KEY)) + 1500 - Date.now();
      if (wait > 0) await new Promise((done) => setTimeout(done, Math.min(wait, 1500)));
      localStorage.setItem(PENDING_KEY, String(Date.now()));
      const res = await fetch(`${API_BASE}/users/${uid}/refresh`, { method: "POST", keepalive: true, headers: { "X-CSRF-Token": csrfToken() } }).finally(() => localStorage.removeItem(PENDING_KEY));
      if (res.status === 401 || res.status === 403) return false;
      if (!res.ok) throw new ApiError(res.status, "ERR_API", "The server is not reachable. Try again in a moment.");
      startSession((await res.json()).data.access_token, uid);
      return true;
    };
    return navigator.locks ? navigator.locks.request("crm-refresh", run) : run();
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function send(path: string, options: RequestInit): Promise<Response> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  if (options.method && options.method !== "GET" && !(options.body instanceof FormData)) headers.set("Idempotency-Key", crypto.randomUUID());
  const attempt = () => {
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    return fetch(API_BASE + path, { ...options, headers });
  };
  let res: Response;
  try {
    if (!accessToken && hasSession()) await refresh();
    res = await attempt();
    if (res.status === 401 && hasSession()) {
      if (await refresh()) res = await attempt();
      if (res.status === 401) {
        endSession();
        window.dispatchEvent(new Event("crm:signed-out"));
      }
    }
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError(0, "ERR_NETWORK", "The server is not reachable. Try again in a moment.");
  }
  if (!res.ok) {
    const err = (await res.json().catch(() => null))?.error ?? {};
    throw new ApiError(res.status, err.code || "ERR_API", err.message || "Something went wrong", err.message_km, err.details);
  }
  return res;
}

export async function apiFetch<T = unknown>(path: string, options: RequestInit = {}): Promise<T> {
  return (await (await send(path, options)).json()).data as T;
}

export function post<T = unknown>(path: string, body?: unknown): Promise<T> {
  return apiFetch<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
}

export function patch<T = unknown>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, { method: "PATCH", body: JSON.stringify(body) });
}

export interface PageMeta {
  page: number;
  page_size: number;
  total: number;
  /** 1 when there are more than `total`: counting stops at 10,000. */
  more?: number;
}

export async function apiFetchPage<T = unknown>(path: string): Promise<{ data: T[]; meta: PageMeta }> {
  return (await send(path, {})).json();
}

export async function downloadFile(path: string, fallbackName: string) {
  const res = await send(path, {});
  const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") || "")?.[1] || fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

// Times are stored in UTC and shown in Phnom Penh time (LOC-03).
const TZ = "Asia/Phnom_Penh";
/** LOC-04: USD with two decimals, KHR with none. */
export function formatMoney(amount: string | number, currency: string): string {
  const digits = currency === "KHR" ? 0 : 2;
  return `${currency} ${Number(amount).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}
export function formatDateTime(iso?: string | null): string {
  return iso ? new Date(iso).toLocaleString("en-GB", { timeZone: TZ, day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";
}
export function formatDate(iso?: string | null): string {
  return iso ? new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { timeZone: "UTC", day: "2-digit", month: "short", year: "numeric" }) : "—";
}
/** A datetime-local value typed in Phnom Penh time (no daylight saving, always UTC+7). */
export function localToIso(value: string): string {
  return new Date(`${value}:00+07:00`).toISOString();
}
/** A date input value some days from today in Phnom Penh. */
export function daysAhead(days: number): string {
  return new Date(Date.now() + 7 * 3_600_000 + days * 86_400_000).toISOString().slice(0, 10);
}
export function isoToLocal(iso: string): string {
  return new Date(new Date(iso).getTime() + 7 * 3_600_000).toISOString().slice(0, 16);
}
