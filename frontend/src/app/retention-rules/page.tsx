"use client";

import { Timer } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ResourcePage } from "@/components/resource-page";
import { labelIn, RETENTION } from "@/lib/options";

export default function RetentionRulesPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "retention-rules", module: "aud", title: "Retention rules", noun: "retention rule", icon: Timer, search: false,
        subtitle: "How long each kind of file is kept. A daily job deletes expired items, except those under legal hold.",
        columns: [
          { key: "category", label: "Category", sort: true, render: (r) => <span className="khmer-safe">{tr(labelIn(RETENTION, r.category))}</span> },
          { key: "days", label: "Days kept", kind: "number", sort: true },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "category", label: "Category", type: "select", options: RETENTION, only: "create" },
          { name: "days", label: "Days kept", type: "number", help: "Items older than this are permanently deleted by the next daily job. For contacts, personal data is erased and business history stays." },
        ],
        detail: ({ row }) => (
          <p className="rounded-lg bg-muted/50 px-3.5 py-2.5 text-sm khmer-safe">
            {tr("Right now: {expired} expired, {eligible} to be deleted, {held} kept by legal hold.", row.preview ?? {})}
          </p>
        ),
      }}
    />
  );
}
