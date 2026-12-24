"use client";

import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, LifeBuoy, MonitorSmartphone, UserRound } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RecoveryCodes } from "@/components/recovery-codes";
import { ErrorNote, useAction } from "@/components/resource-page";
import { apiFetch, errorText, formatDateTime, post } from "@/lib/api";
import { Badge, Button, Card, Input, Modal, PageHeader, Select } from "@/components/ui";

function Recovery({ left }: { left: number }) {
  const { tr, refreshProfile } = useAuth();
  const { busy, error, run } = useAction();
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const renew = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      setCodes((await post<{ recovery_codes: string[] }>("/auth/recovery-codes", { code })).recovery_codes);
      setCode("");
      await refreshProfile();
    });
  };
  return (
    <Card className="space-y-3 p-5 text-sm">
      <h2 className="flex items-center gap-2 font-semibold khmer-safe"><LifeBuoy className="size-4" /> {tr("Recovery codes")}</h2>
      <p className={`khmer-safe ${left < 3 ? "text-warning" : "text-muted-foreground"}`}>{tr("{left} of 10 codes are left.", { left })}</p>
      {codes ? <RecoveryCodes codes={codes} /> : (
        <form onSubmit={renew} className="space-y-3">
          <p className="text-muted-foreground khmer-safe">{tr("New codes replace all earlier ones.")}</p>
          <label className="grid gap-1.5 khmer-safe">{tr("Authenticator Code (6 digits)")}<Input inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} required /></label>
          <ErrorNote>{error}</ErrorNote>
          <Button type="submit" disabled={busy}>{tr("Make new codes")}</Button>
        </form>
      )}
    </Card>
  );
}

interface Session {
  id: string;
  current: boolean;
  created_at: string;
  last_seen_at: string;
  ip_address: string | null;
  user_agent: string | null;
}

/** "Chrome · Windows": enough to recognise one's own device. */
function device(agent: string | null): string {
  const first = (names: [RegExp, string][]) => names.find(([pattern]) => pattern.test(agent ?? ""))?.[1];
  const browser = first([[/Edg/, "Edge"], [/OPR|Opera/, "Opera"], [/SamsungBrowser/, "Samsung Internet"], [/Firefox|FxiOS/, "Firefox"], [/Chrome|CriOS/, "Chrome"], [/Safari/, "Safari"]]);
  const system = first([[/iPhone|iPad/, "iOS"], [/Android/, "Android"], [/Windows/, "Windows"], [/Mac OS/, "macOS"], [/CrOS/, "ChromeOS"], [/Linux/, "Linux"]]);
  return [browser, system].filter(Boolean).join(" · ");
}

function EndForm({ id, onDone }: { id?: string; onDone: () => void }) {
  const { tr } = useAuth();
  const { busy, error, run } = useAction();
  const [password, setPassword] = useState("");
  const end = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await run(() => post("/auth/sessions/end", { current_password: password, ...(id && { session_id: id }) }))) onDone();
  };
  return (
    <form onSubmit={end} className="space-y-3 text-sm">
      <label className="grid gap-1.5 khmer-safe">{tr("Your password")}<Input type="password" autoFocus autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
      <ErrorNote>{error}</ErrorNote>
      <Button type="submit" disabled={busy}>{tr("End")}</Button>
    </form>
  );
}

function Sessions() {
  const { tr } = useAuth();
  const [rows, setRows] = useState<Session[]>([]);
  const [problem, setProblem] = useState("");
  const [ending, setEnding] = useState<Session | "others" | null>(null);
  const close = useCallback(() => setEnding(null), []);
  const load = useCallback(() => apiFetch<Session[]>("/auth/sessions").then(setRows).catch((e) => setProblem(errorText(e))), []);
  useEffect(() => void load(), [load]);

  return (
    <Card className="space-y-3 p-5 text-sm">
      <h2 className="flex items-center gap-2 font-semibold khmer-safe"><MonitorSmartphone className="size-4" /> {tr("Where you are signed in")}</h2>
      <p className="text-muted-foreground khmer-safe">{tr("If you do not recognise one, end it and change your password.")}</p>
      <ErrorNote>{problem}</ErrorNote>
      <ul className="divide-y divide-border">
        {rows.map((s) => (
          <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div>
              <p className="font-medium khmer-safe">{device(s.user_agent) || tr("Unknown device")}</p>
              <p className="text-xs text-muted-foreground khmer-safe">
                {tr("Signed in {start}, last seen {seen}", { start: formatDateTime(s.created_at), seen: formatDateTime(s.last_seen_at) })}{s.ip_address && ` · ${s.ip_address}`}
              </p>
            </div>
            {s.current ? <Badge tone="emerald" dot>{tr("This device")}</Badge> : <Button variant="outline" size="sm" onClick={() => setEnding(s)}>{tr("End")}</Button>}
          </li>
        ))}
      </ul>
      {rows.length > 2 && <Button variant="outline" onClick={() => setEnding("others")}>{tr("End all others")}</Button>}
      <Modal open={ending !== null} onClose={close} title={ending === "others" ? "End all other sessions" : "End this session"} maxWidth="max-w-md">
        <EndForm id={ending && ending !== "others" ? ending.id : undefined} onDone={() => { close(); void load(); }} />
      </Modal>
    </Card>
  );
}

export default function AccountPage() {
  const { user, tr, lang, setLang, roleName, refreshProfile } = useAuth();
  const { busy, error, run } = useAction();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [done, setDone] = useState(false);
  if (!user) return null;

  const change = async (e: React.FormEvent) => {
    e.preventDefault();
    setDone(false);
    const ok = await run(() => post("/auth/change-password", { current_password: current, new_password: next }));
    if (!ok) return;
    setCurrent("");
    setNext("");
    setDone(true);
    await refreshProfile();
  };

  return (
    <div className="space-y-5">
      <PageHeader title="My Account" subtitle={`${user.full_name} · ${roleName}`} icon={UserRound} />
      {user.must_change_password && <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-sm text-warning khmer-safe">{tr("Change your temporary password before continuing")}</p>}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="space-y-3 p-5 text-sm">
          <p><span className="text-muted-foreground khmer-safe">{tr("Workspace")}:</span> {user.tenant.display_name}</p>
          <p className="break-all"><span className="text-muted-foreground khmer-safe">{tr("Login email")}:</span> {user.login_email}</p>
          <p><span className="text-muted-foreground khmer-safe">{tr("Authenticator")}:</span> <Badge tone={user.mfa_enabled ? "emerald" : "slate"} dot>{user.mfa_enabled ? "Yes" : "No"}</Badge></p>
          <div className="grid gap-1.5 pt-2">
            <span className="font-medium khmer-safe">{tr("Interface Language")}</span>
            <Select aria-label={tr("Interface Language")} value={lang} onChange={(e) => setLang(e.target.value as "en" | "km")}>
              <option value="en">English</option>
              <option value="km">ខ្មែរ</option>
            </Select>
          </div>
        </Card>
        <Card className="p-5">
          <form onSubmit={change} className="space-y-3">
            <h2 className="flex items-center gap-2 text-sm font-semibold khmer-safe"><KeyRound className="size-4" /> {tr("Change Password")}</h2>
            <label className="grid gap-1.5 text-sm khmer-safe">{tr("Current password")}<Input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required /></label>
            <label className="grid gap-1.5 text-sm khmer-safe">{tr("New password")}<Input type="password" autoComplete="new-password" minLength={10} value={next} onChange={(e) => setNext(e.target.value)} required /></label>
            <p className="text-xs text-muted-foreground khmer-safe">{tr("At least 10 characters, not a common password. Your other sessions will end.")}</p>
            <ErrorNote>{error}</ErrorNote>
            {done && <p role="status" className="text-sm text-success khmer-safe">{tr("Password changed")}</p>}
            <Button type="submit" disabled={busy}>{tr("Save")}</Button>
          </form>
        </Card>
        {user.recovery_codes_left !== null && <Recovery left={user.recovery_codes_left} />}
        {!user.support && <Sessions />}
      </div>
    </div>
  );
}
