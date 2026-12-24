"use client";

import React from "react";
import { RefreshCw } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";

export default function RenewalsPage() {
  return (
    <ResourcePage
      config={{
        path: "renewals", module: "ren", title: "Renewals", noun: "renewal", icon: RefreshCw,
        subtitle: "The new deal made for each agreement that is about to end.",
        columns: [
          { key: "opportunity_no", label: "New deal", render: (r) => <RecordLink href={`/opportunities?open=${r.opportunity_id}`}>{r.opportunity_no}</RecordLink> },
          { key: "agreement_no", label: "Agreement", render: (r) => <RecordLink href={`/agreements?open=${r.agreement_id}`}>{r.agreement_no}</RecordLink> },
          { key: "opportunity_status", label: "Deal status", kind: "status" },
          { key: "cycle", label: "Agreement ends", kind: "date", sort: true },
          { key: "created_at", label: "Created", kind: "datetime", sort: true },
        ],
        search: false,
      }}
    />
  );
}
