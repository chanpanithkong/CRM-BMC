import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiFetch, daysAhead, endSession, errorText, formatDateTime, formatMoney, isoToLocal, localToIso, post, startSession } from "@/lib/api";
import { setCurrentLang, translate } from "@/lib/i18n";
import km from "@/lib/locales/km.json";
import { NAV_GROUPS, QUICK_ACTIONS } from "@/lib/nav";

const answer = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
type Call = [string, RequestInit & { headers?: HeadersInit }];

beforeEach(() => {
  endSession();
  setCurrentLang("en");
  document.cookie = "crm_csrf=proof";
});

describe("formats", () => {
  it("shows dollars with cents and riel without", () => {
    expect(formatMoney("1234.5", "USD")).toBe("USD 1,234.50");
    expect(formatMoney("4100000.0000", "KHR")).toBe("KHR 4,100,000");
  });
  it("shows and reads times in Phnom Penh", () => {
    expect(formatDateTime("2026-12-31T17:30:00Z")).toBe("01 Jan 2027, 00:30");
    expect(localToIso("2027-01-01T00:30")).toBe("2026-12-31T17:30:00.000Z");
    expect(isoToLocal("2026-12-31T17:30:00Z")).toBe("2027-01-01T00:30");
  });
  it("counts days from the date in Phnom Penh", () => {
    vi.useFakeTimers({ now: new Date("2026-12-31T18:00:00Z") });
    expect(daysAhead(0)).toBe("2027-01-01");
    vi.useRealTimers();
  });
});

describe("requests", () => {
  it("renews an expired session once, with proof that it comes from this site", async () => {
    startSession("old", "u1");
    const calls: Call[] = [];
    vi.stubGlobal("fetch", async (...call: Call) => {
      calls.push(call);
      if (call[0].endsWith("/refresh")) return answer(200, { data: { access_token: "new" } });
      return new Headers(call[1].headers).get("Authorization") === "Bearer new" ? answer(200, { data: [1] }) : answer(401, {});
    });
    expect(await Promise.all([apiFetch("/a"), apiFetch("/b")])).toEqual([[1], [1]]);
    const refreshes = calls.filter((c) => c[0] === "/api/v1/users/u1/refresh");
    expect(refreshes).toHaveLength(1);
    expect(new Headers(refreshes[0][1].headers).get("X-CSRF-Token")).toBe("proof");
  });
  it("signs out when the session cannot be renewed", async () => {
    startSession("old", "u1");
    vi.stubGlobal("fetch", async () => answer(401, { error: { code: "ERR_AUTH", message: "Sign in again" } }));
    const out = vi.fn();
    window.addEventListener("crm:signed-out", out);
    await expect(apiFetch("/a")).rejects.toMatchObject({ status: 401 });
    expect(out).toHaveBeenCalledOnce();
  });
  it("gives every write its own idempotency key", async () => {
    const keys: (string | null)[] = [];
    vi.stubGlobal("fetch", async (...[, o]: Call) => (keys.push(new Headers(o.headers).get("Idempotency-Key")), answer(200, { data: {} })));
    await post("/a", {});
    await post("/a", {});
    expect(new Set(keys).size).toBe(2);
    expect(keys[0]).toBeTruthy();
  });
  it("says so when the server cannot be reached", async () => {
    vi.stubGlobal("fetch", async () => Promise.reject(new TypeError("offline")));
    await expect(apiFetch("/a")).rejects.toMatchObject({ code: "ERR_NETWORK" });
  });
});

describe("languages", () => {
  const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(path.join(dir, e.name)) : [path.join(dir, e.name)]));
  const known = km as Record<string, string>;

  it("has Khmer for every text passed to tr()", () => {
    const missing = files("src").filter((f) => f.endsWith(".tsx")).flatMap((f) => [...readFileSync(f, "utf8").matchAll(/\btr\(\s*"((?:[^"\\]|\\.)+)"/g)].map((m) => JSON.parse(`"${m[1]}"`))).filter((text) => !known[text]);
    expect([...new Set(missing)]).toEqual([]);
  });
  it("has Khmer for the menu", () => {
    const labels = [...NAV_GROUPS.flatMap((g) => [g.label, ...g.items.map((i) => i.label)]), ...QUICK_ACTIONS.map((q) => q.label)];
    expect(labels.filter((l) => translate(l, "km") === l)).toEqual([]);
  });
  it("keeps every placeholder in the Khmer text", () => {
    const names = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join();
    expect(Object.entries(known).filter(([en, k]) => names(en) !== names(k)).map(([en]) => en)).toEqual([]);
  });
  it("shows a server error in the chosen language", () => {
    const e = new ApiError(400, "X", "This recovery code is not valid or was already used.");
    expect(errorText(e)).toBe(e.messageEn);
    setCurrentLang("km");
    expect(errorText(e)).toBe(known[e.messageEn]);
  });
});
