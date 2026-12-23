"use client";

import React from "react";
import { ArrowRightLeft } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";

export default function ConversionsPage() {
  return (
    <ResourcePage
      config={{
        path: "conversions", module: "lea", title: "Conversions", noun: "conversion", icon: ArrowRightLeft, search: false, history: false,
        subtitle: "Leads that became opportunities. These records cannot be changed.",
        columns: [
          { key: "lead_no", label: "Lead", kind: "code" },
          { key: "opportunity_no", label: "Opportunity", kind: "code" },
          { key: "contact_name", label: "Contact" },
          { key: "source_label", label: "Source" },
          { key: "created_at", label: "Converted at", kind: "datetime", sort: true },
        ],
        detail: ({ row }) => (
          <p className="flex flex-wrap gap-4 text-sm">
            <RecordLink href={`/leads?open=${row.lead_id}`}>{row.lead_no}</RecordLink>
            <RecordLink href={`/opportunities?open=${row.opportunity_id}`}>{row.opportunity_no}</RecordLink>
          </p>
        ),
      }}
    />
  );
}
