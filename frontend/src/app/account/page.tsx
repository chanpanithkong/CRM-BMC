"use client";

import React, { useState } from "react";
import { KeyRound, LifeBuoy, UserRound } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RecoveryCodes } from "@/components/recovery-codes";
import { ErrorNote, useAction } from "@/components/resource-page";
import { post } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader, Select } from "@/components/ui";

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
            <p className="text-xs text-muted-foreground khmer-safe">{tr("At least 10 characters with upper case, lower case and a digit. Your other sessions will end.")}</p>
            <ErrorNote>{error}</ErrorNote>
            {done && <p role="status" className="text-sm text-success khmer-safe">{tr("Password changed")}</p>}
            <Button type="submit" disabled={busy}>{tr("Save")}</Button>
          </form>
        </Card>
        {user.recovery_codes_left !== null && <Recovery left={user.recovery_codes_left} />}
      </div>
    </div>
  );
}
