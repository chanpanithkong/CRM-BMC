"use client";

import React, { useState } from "react";
import { KeyRound, UserRound } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, useAction } from "@/components/resource-page";
import { post } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader, Select } from "@/components/ui";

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
      </div>
    </div>
  );
}
