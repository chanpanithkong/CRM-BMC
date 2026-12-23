"use client";

import { FileDown } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { downloadFile } from "@/lib/api";

function Download({ row }: { row: Row }) {
  const { user, tr } = useAuth();
  const { busy, error, run } = useAction();
  if (row.requester_id !== user?.id) return null;
  return (
    <div className="space-y-2">
      {row.state === "READY" && (
        <Button disabled={busy} onClick={() => run(() => downloadFile(`/exports/${row.id}/download`, "audit.csv"))}><FileDown className="size-4" /> {tr("Download")}</Button>
      )}
      {row.state === "APPROVED" && <p className="text-sm text-muted-foreground khmer-safe">{tr("Open an audit event inside the time window and use this approval there to create the file.")}</p>}
      <ErrorNote>{error}</ErrorNote>
    </div>
  );
}

export default function ExportsPage() {
  return (
    <ResourcePage
      config={{
        path: "exports", module: "aud", title: "Exports", noun: "export approval", icon: FileDown,
        subtitle: "Time-limited approvals for an audit reviewer to extract evidence. Only the named reviewer can download.",
        columns: [
          { key: "purpose", label: "Purpose", sort: true },
          { key: "requester_name", label: "Reviewer" },
          { key: "state", label: "Status", kind: "status" },
          { key: "expires_at", label: "Expires", kind: "datetime", sort: true },
          { key: "row_count", label: "Events", kind: "number" },
          { key: "window_from", label: "Window starts", kind: "datetime", detail: true },
          { key: "window_to", label: "Window ends", kind: "datetime", detail: true },
        ],
        canEdit: (r) => r.state !== "READY" && r.row_count === null,
        fields: [
          { name: "requester_id", label: "Reviewer", type: "ref", only: "create", help: "Must be an active audit reviewer.", from: { path: "/users?filter=active:true", label: (r) => `${r.full_name} (${r.login_email})`, nameKey: "requester_name" } },
          { name: "purpose", label: "Purpose" },
          { name: "window_from", label: "Window starts", type: "datetime", only: "create" },
          { name: "window_to", label: "Window ends", type: "datetime", only: "create" },
          { name: "expires_at", label: "Expires", type: "datetime", help: "Phnom Penh time" },
        ],
        detail: ({ row }) => <Download row={row} />,
      }}
    />
  );
}
