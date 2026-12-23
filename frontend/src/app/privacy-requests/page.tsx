"use client";

import React from "react";
import { Download, ShieldQuestion } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, ErrorNote, ResourcePage, useAction } from "@/components/resource-page";
import { Badge, Button } from "@/components/ui";
import { downloadFile, formatDate, post } from "@/lib/api";
import { labelIn, REQUEST_STATUSES, REQUEST_TYPES, YES_NO } from "@/lib/options";

function RequestWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const act = (name: string) => (body: Record<string, unknown>) => post(`/privacy-requests/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const erasure = row.request_type === "ERASURE";
  return (
    <div className="space-y-4 text-sm">
      {row.deferred_at && <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-warning khmer-safe">{tr("Erasure is waiting for a legal hold.")}</p>}
      <ErrorNote>{error}</ErrorNote>
      {row.file_ready && can("cns", "manage") && (
        <Button variant="outline" disabled={busy} onClick={() => run(() => downloadFile(`/privacy-requests/${row.id}/download`, "data.json"))}><Download className="size-4" /> {tr("Download the person's data (this is logged)")}</Button>
      )}
      {can("cns", "update") && row.status === "OPEN" && (
        <ActionForms actions={[{ label: "Verify identity", submit: "Verify identity", fields: [{ name: "identity_check", label: "How identity was checked", help: "No data is released or erased before this step." }], send: act("verify"), onDone: reload }]} />
      )}
      {can("cns", "update") && row.status === "VERIFIED" && (
        <ActionForms
          actions={[
            erasure
              ? { label: "Erase personal data", submit: "Erase personal data", danger: true, fields: [], send: act("complete"), onDone: reload, note: "Permanent. Another data steward than the one who opened or verified the request must do this. Deals, signatures and the audit trail stay." }
              : { label: "Mark as completed", submit: "Mark as completed", fields: [], send: act("complete"), onDone: reload },
          ]}
        />
      )}
    </div>
  );
}

export default function PrivacyRequestsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "privacy-requests", module: "cns", title: "Privacy requests", noun: "privacy request", icon: ShieldQuestion,
        subtitle: "People asking for a copy, a correction or the erasure of their data.",
        columns: [
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "contact_name", label: "Contact" },
          { key: "request_type", label: "Request", render: (r) => tr(labelIn(REQUEST_TYPES, r.request_type)) },
          { key: "deadline", label: "Deadline", sort: true, render: (r) => <span className="inline-flex items-center gap-1.5 whitespace-nowrap">{formatDate(r.deadline)} {r.overdue && <Badge tone="rose">Overdue</Badge>}</span> },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "identity_check", label: "How identity was checked", detail: true },
          { key: "verified_by_name", label: "Verified by", detail: true },
          { key: "completed_at", label: "Completed at", kind: "datetime", detail: true },
          { key: "notes", label: "Notes", detail: true },
        ],
        filters: [
          { name: "status", label: "Status", options: REQUEST_STATUSES },
          { name: "request_type", label: "Request", options: REQUEST_TYPES },
          { name: "overdue", label: "Overdue", options: YES_NO },
        ],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "request_type", label: "Request", type: "select", options: REQUEST_TYPES, only: "create" },
          { name: "deadline", label: "Deadline", type: "date" },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => r.status !== "COMPLETED",
        detail: (ctx) => <RequestWork {...ctx} />,
      }}
    />
  );
}
