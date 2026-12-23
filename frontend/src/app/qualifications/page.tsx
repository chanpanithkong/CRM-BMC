"use client";

import React from "react";
import { ClipboardCheck } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";
import { formatMoney } from "@/lib/api";
import { CURRENCIES } from "@/lib/options";

export default function QualificationsPage() {
  return (
    <ResourcePage
      config={{
        path: "qualifications", module: "lea", title: "Qualifications", noun: "qualification", icon: ClipboardCheck,
        subtitle: "What each prospect needs and can spend.",
        columns: [
          { key: "lead_no", label: "Lead", kind: "code" },
          { key: "prospect_name", label: "Prospect" },
          { key: "need", label: "Need" },
          { key: "budget", label: "Budget", sort: true, render: (r) => formatMoney(r.budget, r.currency) },
          { key: "lead_status", label: "Status", kind: "status" },
        ],
        filters: [{ name: "currency", label: "Currency", options: CURRENCIES }],
        fields: [
          { name: "lead_id", label: "Lead", type: "ref", only: "create", from: { path: "/leads", label: (r) => `${r.doc_no} · ${r.prospect_name}`, nameKey: "lead_no" } },
          { name: "need", label: "Need" },
          { name: "budget", label: "Budget", type: "decimal" },
          { name: "currency", label: "Currency", type: "select", options: CURRENCIES, initial: "USD" },
        ],
        canEdit: (r) => ["NEW", "QUALIFIED"].includes(r.lead_status),
      }}
    />
  );
}
