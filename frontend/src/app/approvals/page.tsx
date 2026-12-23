"use client";

import React from "react";
import { BadgeCheck } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { formatMoney } from "@/lib/api";
import { REVIEW_DECISIONS } from "@/lib/options";

export default function ApprovalsPage() {
  return (
    <ResourcePage
      config={{
        path: "approvals", module: "qte", title: "Approvals", noun: "approval", icon: BadgeCheck, search: false, history: false,
        subtitle: "Decisions on quotes above the discount limit. These records cannot be changed.",
        columns: [
          { key: "quote_no", label: "Quote", kind: "code" },
          { key: "reviewer_name", label: "Reviewer" },
          { key: "decision", label: "Decision", kind: "status", sort: true },
          { key: "discount_pct", label: "Discount", render: (r) => `${Number(r.discount_pct)}%` },
          { key: "total", label: "Total", render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.total, r.currency_code)}</span> },
          { key: "created_at", label: "Decided at", kind: "datetime", sort: true },
          { key: "reason", label: "Reason", detail: true },
        ],
        filters: [{ name: "decision", label: "Decision", options: REVIEW_DECISIONS }],
        detail: ({ row }) => <p className="text-sm"><RecordLink href={`/quotes?open=${row.quote_id}`}>{row.quote_no}</RecordLink></p>,
      }}
    />
  );
}
