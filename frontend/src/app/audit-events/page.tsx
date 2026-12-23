"use client";

import React, { useState } from "react";
import { FileDown, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RefPicker } from "@/components/ref-picker";
import { ErrorNote, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Badge, Button } from "@/components/ui";
import { downloadFile, formatDateTime, post } from "@/lib/api";
import { roleLabel } from "@/lib/options";

function Evidence({ row }: { row: Row }) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [intact, setIntact] = useState<boolean | null>(null);
  const [grant, setGrant] = useState("");
  return (
    <div className="space-y-3 rounded-lg border border-border p-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button size="sm" variant="outline" disabled={busy} onClick={() => run(async () => setIntact((await post<{ intact: boolean }>(`/audit-events/${row.id}/inspect`)).intact))}>
          <ShieldCheck className="size-4" /> {tr("Check that this event is unaltered")}
        </Button>
        {intact !== null && <Badge tone={intact ? "emerald" : "rose"} dot>{intact ? "Unaltered" : "Altered"}</Badge>}
      </div>
      {can("aud", "export") && (
        <div className="space-y-2">
          <label htmlFor="grant" className="text-sm font-medium khmer-safe">{tr("Export evidence with an approval")}</label>
          <RefPicker id="grant" path="/exports" labelOf={(r) => `${r.purpose} · ${formatDateTime(String(r.expires_at))}`} value={grant} onChange={setGrant} />
          <Button size="sm" disabled={busy || !grant} onClick={() => run(async () => {
            await post(`/audit-events/${row.id}/export`, { export_id: grant });
            await downloadFile(`/exports/${grant}/download`, "audit.csv");
          })}>
            <FileDown className="size-4" /> {tr("Export and download")}
          </Button>
        </div>
      )}
      <ErrorNote>{error}</ErrorNote>
    </div>
  );
}

export default function AuditEventsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "audit-events", module: "aud", title: "Audit events", noun: "audit event", icon: ShieldCheck, history: false,
        subtitle: "Every important change, in order. Events cannot be edited or deleted.",
        columns: [
          { key: "seq", label: "No.", kind: "number", sort: true },
          { key: "action", label: "Action", sort: true, render: (r) => tr(r.action) },
          { key: "object_ref", label: "Record", kind: "code" },
          { key: "actor_name", label: "User" },
          { key: "role_code", label: "Role", render: (r) => tr(roleLabel(r.role_code)) },
          { key: "created_at", label: "Time", kind: "datetime", sort: true },
          { key: "reason", label: "Reason", detail: true },
          { key: "ip_address", label: "IP address", kind: "code", detail: true },
          { key: "correlation_id", label: "Request ID", kind: "code", detail: true },
          { key: "before", label: "Before", kind: "json", detail: true },
          { key: "after", label: "After", kind: "json", detail: true },
        ],
        detail: ({ row }) => <Evidence row={row} />,
      }}
    />
  );
}
