"use client";

import React from "react";
import { Gavel } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ActionForms, ResourcePage } from "@/components/resource-page";
import { post } from "@/lib/api";
import { HOLD_STATES } from "@/lib/options";

export default function HoldsPage() {
  const { can } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "holds", module: "cns", title: "Holds", noun: "hold", icon: Gavel,
        subtitle: "Legal holds. A held contact is never erased, by request or by the daily job, until the hold is released.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "reason", label: "Reason" },
          { key: "review_on", label: "Review on", kind: "date", sort: true },
          { key: "state", label: "Status", kind: "status" },
          { key: "released_at", label: "Released at", kind: "datetime", detail: true },
        ],
        filters: [{ name: "state", label: "Status", options: HOLD_STATES }],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "reason", label: "Reason" },
          { name: "review_on", label: "Review on", type: "date", help: "Data stewards are reminded on this day. The hold stays until someone releases it." },
        ],
        canEdit: (r) => r.state === "ACTIVE",
        detail: ({ row, reload }) =>
          row.state === "ACTIVE" && can("cns", "manage") ? (
            <ActionForms actions={[{ label: "Release hold", submit: "Release hold", danger: true, fields: [{ name: "reason", label: "Reason" }], send: (body) => post(`/holds/${row.id}/release`, { ...body, row_version: row.row_version }), onDone: reload }]} />
          ) : null,
      }}
    />
  );
}
