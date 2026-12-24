import { act, render } from "@testing-library/react";
import React from "react";
import { vi } from "vitest";
import { AuthProvider } from "@/components/auth-provider";
import { endSession, startSession } from "@/lib/api";
import { NAV_GROUPS } from "@/lib/nav";
import recorded from "./answers.json";
import { goTo } from "./navigation";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Any = any;
/** Real answers of the API to the demo data, recorded by backend/tests/test_page_answers.py. */
export const ANSWERS = recorded as Record<string, { data: Any; meta?: Any }>;

const ACTIONS = ["view", "create", "update", "approve", "manage", "export"];
export const everything = Object.fromEntries(
  ["dashboard", ...NAV_GROUPS.flatMap((g) => g.items.map((i) => i.module))].map((m) => [m, Object.fromEntries(ACTIONS.map((a) => [a, true]))])
);

export interface Sent {
  method: string;
  path: string;
  query: URLSearchParams;
  body: Any;
}
type Answer = (sent: Sent) => unknown;
export class Refused {
  constructor(public status: number, public error: Record<string, unknown>) {}
}

/** Answers GET from the recording; `over` answers "METHOD /path" first. Returns what was sent. */
export function serve(over: Record<string, Answer> = {}) {
  const sent: Sent[] = [];
  const unknown: string[] = [];
  vi.stubGlobal("fetch", async (address: string, o: RequestInit = {}) => {
    const url = new URL(address, "http://localhost");
    const one: Sent = {
      method: o.method ?? "GET", path: url.pathname.replace("/api/v1", ""), query: url.searchParams,
      body: o.body instanceof FormData ? Object.fromEntries(o.body) : o.body ? JSON.parse(String(o.body)) : undefined,
    };
    sent.push(one);
    const special = over[`${one.method} ${one.path}`] as Answer | undefined;
    let answer: unknown = special?.(one);
    if (answer instanceof Refused) return new Response(JSON.stringify({ error: answer.error }), { status: answer.status });
    if (special) answer = { data: answer ?? {}, meta: { page: 1, page_size: 10, total: Array.isArray(answer) ? answer.length : 0 } };
    else if (ANSWERS[one.path]) answer = ANSWERS[one.path];
    else if (one.method === "GET") {
      unknown.push(one.path);
      return new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Not found" } }), { status: 404 });
    } else answer = { data: { id: "new-id", row_version: 1 } };
    return new Response(JSON.stringify(answer), { status: 200 });
  });
  return { sent, unknown, last: (method: string) => sent.filter((s) => s.method === method).at(-1), writes: () => sent.filter((s) => s.method !== "GET") };
}

export const me = (over: Record<string, unknown> = {}) => ({ ...ANSWERS["/auth/me"].data, must_change_password: false, permissions: everything, support: null, ...over });

/** Opens a page as a signed-in person who may do everything, unless `user` says otherwise. */
export async function open(Page: React.ComponentType, url: string, over: Record<string, Answer> = {}, user: Record<string, unknown> = {}) {
  startSession("token", "user");
  goTo(url);
  const server = serve({ "GET /auth/me": () => me(user), ...over });
  const view = await act(async () => render(<AuthProvider><Page /></AuthProvider>));
  return { ...server, ...view };
}

export function reset() {
  endSession();
  localStorage.clear();
  goTo("/");
}
