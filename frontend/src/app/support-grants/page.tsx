"use client";

import React, { useEffect, useState } from "react";
import { Headset } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ErrorNote, ResourcePage, useAction } from "@/components/resource-page";
import { Button, Input, Select } from "@/components/ui";
import { apiFetch, post } from "@/lib/api";
import { labelIn } from "@/lib/options";

const ROLES = [
  { value: "DATA_STEWARD", label: "Accounts, contacts and preferences" },
  { value: "SUPPORT_AGENT", label: "Cases, accounts and quotes" },
  { value: "CAMPAIGN_MANAGER", label: "Campaigns and accounts" },
  { value: "BUSINESS_ANALYST", label: "Reports" },
];

function Decision({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [branches, setBranches] = useState<{ id: string; branch_code: string; city: string }[]>([]);
  const [form, setForm] = useState({ branch_id: "", role: ROLES[0].value, hours: "2", may_change: false });
  const asked = row.state === "REQUESTED";
  useEffect(() => {
    if (!asked) return;
    apiFetch<{ id: string; branch_code: string; city: string }[]>("/branches?filter=active:true").then((all) => {
      setBranches(all);
      setForm((f) => ({ ...f, branch_id: all[0]?.id ?? "" }));
    }).catch(() => undefined);
  }, [asked]);
  if (!can("iam", "manage")) return null;
  const act = (action: string, extra = {}) => run(() => post(`/support-grants/${row.id}/${action}`, { row_version: row.row_version, ...extra }).then(reload));
  return (
    <div className="space-y-3 text-sm">
      <ErrorNote>{error}</ErrorNote>
      {asked && (
        <form className="space-y-3 rounded-lg border border-border p-4" onSubmit={(e) => { e.preventDefault(); act("approve", { ...form, hours: Number(form.hours) }); }}>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="grid gap-1.5">
              <label htmlFor="g-branch" className="font-medium khmer-safe">{tr("Branch")}</label>
              <Select id="g-branch" value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
                {branches.map((b) => <option key={b.id} value={b.id}>{`${b.branch_code} · ${b.city}`}</option>)}
              </Select>
            </div>
            <div className="grid gap-1.5 sm:order-last sm:col-span-2">
              <label htmlFor="g-role" className="font-medium khmer-safe">{tr("What they may see")}</label>
              <Select id="g-role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                {ROLES.map((r) => <option key={r.value} value={r.value}>{tr(r.label)}</option>)}
              </Select>
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="g-hours" className="font-medium khmer-safe">{tr("Hours (at most 24)")}</label>
              <Input id="g-hours" type="number" min={1} max={24} required value={form.hours} onChange={(e) => setForm({ ...form, hours: e.target.value })} />
            </div>
          </div>
          <label className="flex items-center gap-2 khmer-safe"><input type="checkbox" checked={form.may_change} onChange={(e) => setForm({ ...form, may_change: e.target.checked })} /> {tr("They may also change records, not only look")}</label>
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={busy || !form.branch_id}>{tr("Approve")}</Button>
            <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => act("decline")}>{tr("Decline")}</Button>
          </div>
        </form>
      )}
      {row.state === "ACTIVE" && <Button size="sm" variant="danger" disabled={busy} onClick={() => act("end")}>{tr("End access now")}</Button>}
      {row.status !== "REQUESTED" && row.status !== "DECLINED" && <p className="text-muted-foreground khmer-safe">{tr("Everything the operator opened or changed is in the history below.")}</p>}
    </div>
  );
}

export default function SupportGrantsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "support-grants", module: "iam", title: "Support access", noun: "request", icon: Headset,
        subtitle: "The software provider cannot open your data until you approve a request here. The approval ends by itself.",
        columns: [
          { key: "operator", label: "Operator", sort: true },
          { key: "reason", label: "Reason" },
          { key: "state", label: "Status", kind: "status" },
          { key: "created_at", label: "Asked", kind: "datetime", sort: true },
          { key: "expires_at", label: "Ends", kind: "datetime", sort: true },
          { key: "role", label: "What they may see", detail: true, render: (r) => (r.role ? tr(labelIn(ROLES, r.role)) : "—") },
          { key: "branch_code", label: "Branch", detail: true },
          { key: "may_change", label: "May change records", kind: "bool", detail: true },
          { key: "decided_by_name", label: "Decided by", detail: true },
          { key: "ended_at", label: "Ended", kind: "datetime", detail: true },
        ],
        filters: [{ name: "status", label: "Status", options: ["REQUESTED", "ACTIVE", "DECLINED", "ENDED"].map((s) => ({ value: s, label: s })) }],
        detail: (ctx) => <Decision key={`${ctx.row.id}-${ctx.row.row_version}`} {...ctx} />,
      }}
    />
  );
}
