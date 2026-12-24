"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiFetch, ApiError, endSession, hasSession, patch, post, startSession } from "@/lib/api";
import { DICTIONARY, Lang, setCurrentLang, translate, tStatus } from "@/lib/i18n";

export interface BranchOption {
  id: string;
  branch_code: string;
  city: string;
  role: string;
}

export interface UserProfile {
  id: string;
  login_email: string;
  full_name: string;
  preferred_lang: Lang;
  must_change_password: boolean;
  mfa_enabled: boolean;
  recovery_codes_left: number | null;
  tenant: { id: string; slug: string; display_name: string };
  branch_id: string;
  role: string;
  role_name_en: string;
  role_name_km: string;
  permissions: Record<string, Record<string, boolean>>;
  branches: BranchOption[];
  khr_per_usd: string | null;
  /** Set for a platform operator the administrator let in for a while (SEC-33). */
  support: { operator: string; expires_at: string; may_change: boolean } | null;
}

interface SignInResult {
  mfa_required?: boolean;
  mfa_enrollment_required?: boolean;
  enrollment_token?: string;
  access_token?: string;
  user_id?: string;
  recovery_codes?: string[];
}

export interface Credentials {
  workspace: string;
  login_email: string;
  password: string;
  totp_code?: string;
  recovery_code?: string;
}

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  lang: Lang;
  setLang: (l: Lang) => void;
  roleName: string;
  switchBranch: (id: string) => Promise<void>;
  t: (typeof DICTIONARY)["en"] | (typeof DICTIONARY)["km"];
  tr: (text: string, vars?: Record<string, string | number | null | undefined>) => string;
  ts: (status: string) => string;
  can: (module: string, action?: string) => boolean;
  /** Resolves with the next step when a second factor is needed, or null once signed in. */
  login: (c: Credentials) => Promise<SignInResult | null>;
  /** Resolves with the recovery codes to show, and what to call once the person has kept them. */
  confirmEnrollment: (token: string, code: string) => Promise<{ codes: string[]; enter: () => Promise<void> }>;
  /** Signs a platform operator in with the one-time link. */
  openSupport: (token: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

/** Pages that open without signing in. */
export const PUBLIC_PAGES = ["/login", "/unsubscribe", "/quote-offer", "/operator"];

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [lang, setLangState] = useState<Lang>("en");
  const pathname = usePathname();
  const router = useRouter();

  const applyLang = useCallback((l: Lang) => {
    setLangState(l);
    setCurrentLang(l);
    try {
      localStorage.setItem("app.lang", l);
    } catch {
      // storage may be blocked; the choice still applies to this page
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    if (!hasSession()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<UserProfile>("/auth/me");
      setUser(me);
      applyLang(me.preferred_lang);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setUser(null);
    } finally {
      setLoading(false);
    }
  }, [applyLang]);

  useEffect(() => {
    const saved = localStorage.getItem("app.lang");
    if (saved === "km") applyLang("km");
    refreshProfile();
    const out = () => setUser(null);
    window.addEventListener("crm:signed-out", out);
    return () => window.removeEventListener("crm:signed-out", out);
  }, [refreshProfile, applyLang]);

  useEffect(() => {
    if (loading) return;
    if (pathname !== "/login" && PUBLIC_PAGES.includes(pathname)) return;
    if (!user && pathname !== "/login") router.replace("/login");
    else if (user && pathname === "/login") router.replace("/");
    else if (user?.must_change_password && pathname !== "/account") router.replace("/account");
  }, [loading, user, pathname, router]);

  const setLang = (l: Lang) => {
    applyLang(l);
    if (user) {
      setUser({ ...user, preferred_lang: l });
      patch("/auth/me/language", { preferred_lang: l }).catch(() => undefined);
    }
  };

  const tr = useCallback(
    (text: string, vars?: Record<string, string | number | null | undefined>) => translate(text, lang, vars),
    [lang]
  );
  const ts = useCallback((status: string) => tStatus(status, lang), [lang]);
  const can = useCallback((module: string, action = "view") => Boolean(user?.permissions[module]?.[action]), [user]);

  const enter = async (r: SignInResult) => {
    startSession(r.access_token!, r.user_id!);
    await refreshProfile();
  };

  const login = async (c: Credentials) => {
    const r = await post<SignInResult>("/tenants/login", c);
    if (!r.access_token) return r;
    await enter(r);
    return null;
  };

  const confirmEnrollment = async (token: string, code: string) => {
    const r = await post<SignInResult>("/auth/mfa/confirm", { enrollment_token: token, code });
    return { codes: r.recovery_codes ?? [], enter: () => enter(r) };
  };

  const openSupport = async (token: string) => enter(await post<SignInResult>("/support-grants/open", { token }));

  const switchBranch = async (id: string) => {
    await post("/auth/switch-branch", { branch_id: id });
    await refreshProfile();
    router.push("/");
  };

  const logout = async () => {
    try {
      if (user) await post(`/users/${user.id}/logout`);
    } catch {
      // the session may already be gone
    }
    endSession();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user, loading, lang, setLang, switchBranch, tr, ts, can, login, confirmEnrollment, openSupport, logout, refreshProfile,
        t: DICTIONARY[lang],
        roleName: user ? (lang === "km" ? user.role_name_km : user.role_name_en) : "",
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
