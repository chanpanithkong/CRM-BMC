"use client";

import React from "react";
import { FileSignature } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { formatMoney } from "@/lib/api";

export default function AcceptancesPage() {
  return (
    <ResourcePage
      config={{
        path: "acceptances", module: "qte", title: "Acceptances", noun: "acceptance", icon: FileSignature, history: false,
        subtitle: "Customer signatures, each against one revision. These records cannot be changed.",
        columns: [
          { key: "quote_no", label: "Quote", kind: "code" },
          { key: "signer", label: "Signed by", sort: true },
          { key: "evidence_ref", label: "Evidence reference" },
          { key: "total", label: "Total", render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.total, r.currency_code)}</span> },
          { key: "created_at", label: "Recorded at", kind: "datetime", sort: true },
        ],
        detail: ({ row }) => <p className="text-sm"><RecordLink href={`/quotes?open=${row.quote_id}`}>{row.quote_no}</RecordLink></p>,
      }}
    />
  );
}
