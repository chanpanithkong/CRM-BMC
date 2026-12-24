"use client";

import React, { useEffect, useState } from "react";
import { Building2, Contact, FileUp, Loader2, LockKeyhole, ScrollText, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RecoveryCodes } from "@/components/recovery-codes";
import { ErrorNote, useAction } from "@/components/resource-page";
import { Button, Input } from "@/components/ui";
import { post } from "@/lib/api";

// Fictional accounts from backend app/services/seed.py SEED_USERS. Left out of production builds.
const DEMO_ACCOUNTS =
  process.env.NODE_ENV === "production" && process.env.NEXT_PUBLIC_DEMO_LOGINS !== "true"
    ? []
    : [
        { role: "Tenant administrator", u: "admin@tonle.test", p: "Admin@2026!" },
        { role: "Data steward", u: "steward@tonle.test", p: "Steward@2026!" },
        { role: "Data steward (second)", u: "reviewer@tonle.test", p: "Reviewer@2026!" },
        { role: "Sales representative", u: "seller@tonle.test", p: "Seller@2026!" },
        { role: "Sales manager", u: "manager@tonle.test", p: "Manager@2026!" },
        { role: "Campaign manager", u: "marketer@tonle.test", p: "Marketer@2026!" },
        { role: "Support agent", u: "agent@tonle.test", p: "Support@2026!" },
        { role: "Audit reviewer", u: "auditor@tonle.test", p: "Auditor@2026!" },
        { role: "Business analyst", u: "analyst@tonle.test", p: "Analyst@2026!" },
      ];
const DEMO_WORKSPACE = "tonle";

const FEATURES = [
  { icon: Contact, title: "One record per customer", text: "Accounts, sites, contacts and channels, with duplicates reviewed by a person before any merge." },
  { icon: FileUp, title: "Imports you can repeat safely", text: "Check a file first, then load the valid rows once. Sending the same file again adds nothing." },
  { icon: ShieldCheck, title: "Private by default", text: "Contact addresses are encrypted and hidden, and every reveal is recorded." },
  { icon: ScrollText, title: "Evidence that cannot be edited", text: "Each change is chained to the one before it, so tampering shows." },
];

interface Enrollment {
  token: string;
  secret: string;
  qr: string;
}

export default function LoginPage() {
  const { login, confirmEnrollment, lang, setLang, tr } = useAuth();
  const [workspace, setWorkspace] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [mfaRequired, setMfaRequired] = useState(false);
  const [enrollment, setEnrollment] = useState<Enrollment | null>(null);
  const [recovery, setRecovery] = useState(false);
  const [kept, setKept] = useState<{ codes: string[]; enter: () => Promise<void> } | null>(null);
  const { busy, error, run } = useAction();

  useEffect(() => {
    setWorkspace(localStorage.getItem("crm.workspace") ?? "");
  }, []);

  const restart = () => {
    setMfaRequired(false);
    setEnrollment(null);
    setCode("");
    setRecovery(false);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      if (kept) return kept.enter();
      if (enrollment) return setKept(await confirmEnrollment(enrollment.token, code));
      const next = await login({ workspace, login_email: email, password, ...(mfaRequired ? (recovery ? { recovery_code: code } : { totp_code: code }) : {}) });
      localStorage.setItem("crm.workspace", workspace);
      if (next?.mfa_required) setMfaRequired(true);
      if (next?.enrollment_token) {
        const setup = await post<{ secret: string; qr: string }>("/auth/mfa/enroll", { enrollment_token: next.enrollment_token });
        setEnrollment({ token: next.enrollment_token, ...setup });
      }
    });
  };

  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-[linear-gradient(150deg,oklch(0.3_0.06_175),oklch(0.22_0.045_195))] p-12 text-white lg:flex lg:flex-col">
        <div aria-hidden className="absolute -top-24 -left-24 size-96 rounded-full bg-[oklch(0.6_0.12_165)] opacity-25 blur-3xl" />
        <div aria-hidden className="absolute -right-20 bottom-0 size-80 rounded-full bg-[oklch(0.75_0.13_80)] opacity-20 blur-3xl" />
        <div aria-hidden className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(255_255_255/0.06)_1px,transparent_0)] [background-size:22px_22px]" />

        <div className="relative flex items-center gap-3">
          <span className="relative grid size-10 place-items-center rounded-xl bg-white/12 ring-1 ring-white/20 backdrop-blur">
            <Building2 className="size-5" />
            <span className="absolute -right-0.5 -bottom-0.5 size-3 rounded-full border-2 border-[oklch(0.28_0.055_180)] bg-[oklch(0.78_0.13_80)]" />
          </span>
          <div>
            <p className="font-semibold tracking-tight">CRM</p>
            <p className="text-xs text-white/60 khmer-safe">{tr("Customer Relationship Management")}</p>
          </div>
        </div>

        <div className="relative mt-auto max-w-lg">
          <h2 className="text-3xl leading-tight font-semibold tracking-tight khmer-safe">
            {tr("Every customer, commitment and conversation in one workspace.")}
          </h2>
          <ul className="mt-8 grid gap-5">
            {FEATURES.map((f) => (
              <li key={f.title} className="flex gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <f.icon className="size-4" />
                </span>
                <span>
                  <span className="block text-sm font-medium khmer-safe">{tr(f.title)}</span>
                  <span className="block text-sm text-white/65 khmer-safe">{tr(f.text)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>

      <main className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-sm">
          <div className="mb-6 flex justify-end gap-1 text-xs">
            {(["en", "km"] as const).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => setLang(l)}
                aria-pressed={lang === l}
                className={`cursor-pointer rounded-full border px-3 py-1 transition-colors ${
                  lang === l
                    ? "border-primary bg-primary/10 text-primary font-medium"
                    : "border-border text-muted-foreground hover:text-foreground"
                }`}
              >
                {l === "en" ? "English" : "ខ្មែរ"}
              </button>
            ))}
          </div>

          <div className="mb-8 lg:hidden">
            <p className="text-lg font-semibold">CRM</p>
            <p className="text-sm text-muted-foreground khmer-safe">{tr("Customer Relationship Management")}</p>
          </div>

          <h1 className="text-2xl font-semibold tracking-tight text-foreground khmer-safe">{tr("Welcome back")}</h1>
          <p className="mt-1 mb-7 text-sm text-muted-foreground khmer-safe">{tr("Sign in with your staff account to continue.")}</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <ErrorNote>{error}</ErrorNote>
            {!enrollment && !mfaRequired && (
              <>
                <label className="grid gap-1.5 text-sm font-medium khmer-safe">
                  {tr("Workspace")}
                  <Input className="h-10" autoComplete="organization" autoCapitalize="none" value={workspace} onChange={(e) => setWorkspace(e.target.value)} required />
                </label>
                <label className="grid gap-1.5 text-sm font-medium khmer-safe">
                  {tr("Login email")}
                  <Input className="h-10" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
                </label>
                <label className="grid gap-1.5 text-sm font-medium khmer-safe">
                  {tr("Password")}
                  <Input className="h-10" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
                </label>
                <p className="text-xs text-muted-foreground khmer-safe">{tr("Forgot your password? Ask your workspace administrator to set a temporary one.")}</p>
              </>
            )}
            {kept && <RecoveryCodes codes={kept.codes} />}
            {enrollment && !kept && (
              <div className="space-y-3 text-sm">
                <p className="khmer-safe">{tr("Your role needs a second step. Scan this code with an authenticator app, then enter the 6 digits it shows.")}</p>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={enrollment.qr} alt={tr("QR code for your authenticator app")} className="mx-auto size-44 rounded-lg bg-white p-1" />
                <p className="text-xs text-muted-foreground khmer-safe">{tr("Cannot scan? Enter this key:")} <code className="font-mono break-all text-foreground select-all">{enrollment.secret}</code></p>
              </div>
            )}
            {(mfaRequired || enrollment) && !kept && !recovery && (
              <label className="grid gap-1.5 text-sm font-medium khmer-safe">
                {tr("Authenticator Code (6 digits)")}
                <Input className="h-10 font-mono tracking-widest" autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} required />
              </label>
            )}
            {recovery && (
              <label className="grid gap-1.5 text-sm font-medium khmer-safe">
                {tr("Recovery code")}
                <Input className="h-10 font-mono" autoFocus autoComplete="off" minLength={16} maxLength={32} value={code} onChange={(e) => setCode(e.target.value)} required />
              </label>
            )}
            <Button type="submit" className="h-10 w-full khmer-safe" disabled={busy}>
              {busy ? <Loader2 className="size-4 animate-spin" /> : <LockKeyhole className="size-4" />}
              {tr(kept ? "I have kept them, continue" : "Sign in")}
            </Button>
            {mfaRequired && <Button type="button" variant="ghost" className="w-full khmer-safe" onClick={() => (setCode(""), setRecovery(!recovery))}>{tr(recovery ? "Use the authenticator instead" : "Use a recovery code instead")}</Button>}
            {(mfaRequired || enrollment) && !kept && <Button type="button" variant="ghost" className="w-full khmer-safe" onClick={restart}>{tr("Start again")}</Button>}
          </form>

          {DEMO_ACCOUNTS.length > 0 && !enrollment && !mfaRequired && (
            <div className="mt-6 border-t border-border pt-4">
              <p className="mb-2.5 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase khmer-safe">{tr("Demo accounts")}</p>
              <div className="grid grid-cols-2 gap-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.u}
                    type="button"
                    onClick={() => (setWorkspace(DEMO_WORKSPACE), setEmail(acc.u), setPassword(acc.p))}
                    aria-pressed={email === acc.u}
                    className={`cursor-pointer rounded-lg border px-2.5 py-1.5 text-left text-xs font-medium transition-colors khmer-safe ${
                      email === acc.u ? "border-primary/40 bg-accent text-accent-foreground" : "border-border bg-card text-foreground hover:bg-muted/50"
                    }`}
                  >
                    {tr(acc.role)}
                  </button>
                ))}
              </div>
            </div>
          )}

          <p className="mt-6 border-t border-border pt-4 text-xs text-muted-foreground khmer-safe">
            {tr("Authorised staff only. Sign-in activity, failed attempts and lockouts are audited.")}
          </p>
        </div>
      </main>
    </div>
  );
}
