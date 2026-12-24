"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Building2, GitMerge, ScanSearch } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RefPicker } from "@/components/ref-picker";
import { Timeline } from "@/components/timeline";
import { type ActionContext, ErrorNote, ResourcePage, useAction } from "@/components/resource-page";
import { Badge, Button, Input } from "@/components/ui";
import { post } from "@/lib/api";

interface Candidate {
  contact_id: string;
  contact_name: string;
  candidate_id: string | null;
  candidate_name: string | null;
  basis: "SHARED_VERIFIED_CHANNEL" | "SHARED_UNVERIFIED_CHANNEL" | "SAME_NAME_ONLY";
}

const BASIS = { SHARED_VERIFIED_CHANNEL: "Same verified channel", SHARED_UNVERIFIED_CHANNEL: "Same unverified channel", SAME_NAME_ONLY: "Same name only" };

function Duplicates({ row, reload }: ActionContext) {
  const { user, tr } = useAuth();
  const { busy, error, run } = useAction();
  const [found, setFound] = useState<Candidate[] | null>(null);
  const [keep, setKeep] = useState({ id: "", name: "" });
  const [retire, setRetire] = useState({ id: "", name: "" });
  const [preset, setPreset] = useState(0); // remounts the pickers when code, not the user, sets the pair
  const [reason, setReason] = useState("");
  const [done, setDone] = useState("");
  const steward = user?.role === "DATA_STEWARD";

  const merge = () =>
    run(async () => {
      await post(`/accounts/${row.id}/merge`, { survivor_id: keep.id, retired_id: retire.id, reason, row_version: row.row_version });
      setDone(tr("Contacts merged. Both records now open the surviving contact."));
      setKeep({ id: "", name: "" });
      setRetire({ id: "", name: "" });
      setPreset((n) => n + 1);
      setReason("");
      setFound(null);
      reload();
    });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 text-sm">
        <Link className="text-primary underline khmer-safe" href={`/contacts?filter=account_id:${row.id}`}>{tr("Contacts")} ({row.counts?.contacts ?? 0})</Link>
        <Link className="text-primary underline khmer-safe" href={`/sites?filter=account_id:${row.id}`}>{tr("Sites")} ({row.counts?.sites ?? 0})</Link>
      </div>
      <Button variant="outline" size="sm" disabled={busy} onClick={() => run(async () => setFound((await post<{ candidates: Candidate[] }>(`/accounts/${row.id}/match`, {})).candidates))}>
        <ScanSearch className="size-4" /> {tr("Find possible duplicates")}
      </Button>
      {found && (
        <ul className="divide-y divide-border rounded-lg border border-border text-sm">
          {found.length === 0 && <li className="p-3 text-muted-foreground khmer-safe">{tr("No possible duplicates found")}</li>}
          {found.map((c) => (
            <li key={`${c.contact_id}-${c.candidate_id}-${c.basis}`} className="flex flex-wrap items-center justify-between gap-2 p-3">
              <span className="khmer-safe">{c.contact_name} ↔ {c.candidate_name ?? tr("a contact outside your accounts")}</span>
              <span className="flex items-center gap-2">
                <Badge tone={c.basis === "SHARED_VERIFIED_CHANNEL" ? "amber" : "slate"}>{BASIS[c.basis]}</Badge>
                {steward && c.candidate_id && (
                  <Button size="sm" variant="ghost" onClick={() => (setKeep({ id: c.contact_id, name: c.contact_name }), setRetire({ id: c.candidate_id!, name: c.candidate_name! }), setPreset((n) => n + 1))}>
                    {tr("Review")}
                  </Button>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
      <ErrorNote>{error}</ErrorNote>
      {done && <p role="status" className="text-sm text-success khmer-safe">{done}</p>}
      {steward && (
        <div className="space-y-3 rounded-lg border border-border p-4">
          <h4 className="flex items-center gap-2 text-sm font-semibold khmer-safe"><GitMerge className="size-4" /> {tr("Merge two contacts")}</h4>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="grid gap-1.5">
              <label htmlFor="keep" className="text-sm khmer-safe">{tr("Contact to keep")}</label>
              <RefPicker key={`keep${preset}`} id="keep" path={`/contacts?filter=account_id:${row.id}`} labelOf={(r) => String(r.full_name)} value={keep.id} initialLabel={keep.name} onChange={(id) => setKeep((k) => ({ ...k, id }))} />
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="retire" className="text-sm khmer-safe">{tr("Contact to retire")}</label>
              <RefPicker key={`retire${preset}`} id="retire" path="/contacts" labelOf={(r) => `${r.full_name} · ${r.account_name}`} value={retire.id} initialLabel={retire.name} onChange={(id) => setRetire((k) => ({ ...k, id }))} />
            </div>
          </div>
          <Input aria-label={tr("Reason")} placeholder="Reason" maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} />
          <p className="text-xs text-muted-foreground khmer-safe">{tr("Channels and activity move to the kept contact. A merge cannot be undone.")}</p>
          <Button variant="danger" disabled={busy || !keep.id || !retire.id || !reason.trim()} onClick={merge}>{tr("Merge")}</Button>
        </div>
      )}
    </div>
  );
}

export default function AccountsPage() {
  return (
    <ResourcePage
      config={{
        path: "accounts", module: "acc", title: "Accounts", noun: "account", icon: Building2,
        subtitle: "Customer organisations and the sales representative responsible for each.",
        columns: [
          { key: "legal_name", label: "Legal name", sort: true },
          { key: "owner_name", label: "Owner" },
          { key: "province", label: "Province", sort: true },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        canCreate: (role) => role !== "SALES_REPRESENTATIVE",
        fields: [
          { name: "legal_name", label: "Legal name" },
          { name: "owner_id", label: "Owner", type: "ref", from: { path: "/accounts/owners", label: (r) => String(r.full_name), nameKey: "owner_name" } },
          { name: "province", label: "Province" },
        ],
        detail: (ctx) => <><Timeline accountId={ctx.row.id} /><Duplicates {...ctx} /></>,
      }}
    />
  );
}
