"use client";

import React, { useState } from "react";
import { ShieldOff, UserX, Users } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ErrorNote, ResourcePage, useAction } from "@/components/resource-page";
import { Button, Input } from "@/components/ui";
import { post } from "@/lib/api";
import { LANGUAGES, YES_NO } from "@/lib/options";

function MemberActions({ row, reload }: ActionContext) {
  const { user, tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [reason, setReason] = useState("");
  if (!can("iam", "manage") || row.id === user?.id || (!row.active && !row.mfa_enabled)) return null;
  const act = (path: string, body: object) => run(() => post(path, { reason, row_version: row.row_version, ...body }).then(() => (setReason(""), reload())));
  return (
    <div className="space-y-3 rounded-lg border border-border p-4">
      <label className="block text-sm font-medium khmer-safe" htmlFor="reason">{tr("Reason (recorded in the audit trail)")}</label>
      <Input id="reason" value={reason} maxLength={255} onChange={(e) => setReason(e.target.value)} />
      <ErrorNote>{error}</ErrorNote>
      <div className="flex flex-wrap gap-2">
        {row.active && (
          <Button variant="danger" disabled={busy || !reason.trim()} onClick={() => act("/tenants/disable", { user_id: row.id })}>
            <UserX className="size-4" /> {tr("Disable and end all sessions")}
          </Button>
        )}
        {row.mfa_enabled && (
          <Button variant="outline" disabled={busy || !reason.trim()} onClick={() => act(`/users/${row.id}/reset-mfa`, {})}>
            <ShieldOff className="size-4" /> {tr("Reset authenticator")}
          </Button>
        )}
      </div>
    </div>
  );
}

export default function UsersPage() {
  return (
    <ResourcePage
      config={{
        path: "users", module: "iam", title: "Users", noun: "user", icon: Users,
        subtitle: "People who can sign in. Roles are granted per branch under Memberships.",
        columns: [
          { key: "full_name", label: "Full name", sort: true },
          { key: "login_email", label: "Login email", sort: true },
          { key: "active", label: "Active", kind: "bool" },
          { key: "mfa_enabled", label: "Authenticator", kind: "bool" },
          { key: "last_login_at", label: "Last sign-in", kind: "datetime" },
          { key: "must_change_password", label: "Must change password", kind: "bool", detail: true },
          { key: "temporary_until", label: "Temporary password ends", kind: "datetime", detail: true },
          { key: "created_at", label: "Created", kind: "datetime", detail: true },
        ],
        filters: [{ name: "active", label: "Active", options: YES_NO }],
        fields: [
          { name: "full_name", label: "Full name" },
          { name: "login_email", label: "Login email", type: "email" },
          { name: "password", label: "Temporary password", type: "password", only: "create", help: "At least 10 characters, not a common password. The user must change it at the first sign-in, within 7 days." },
          { name: "password", label: "New temporary password", type: "password", only: "edit", optional: true, help: "Leave empty to keep the current password. Setting one ends this user's sessions." },
          { name: "preferred_lang", label: "Language", type: "select", options: LANGUAGES, initial: "en" },
          { name: "active", label: "Active", type: "bool", initial: true },
        ],
        detail: (ctx) => <MemberActions {...ctx} />,
      }}
    />
  );
}
