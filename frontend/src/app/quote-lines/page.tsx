"use client";

import React from "react";
import { ListOrdered } from "lucide-react";
import { LINE_FIELDS } from "@/components/quote-work";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { formatMoney } from "@/lib/api";

const money = (key: string) =>
  function Money(r: Record<string, string>) {
    return <span className="whitespace-nowrap tabular-nums">{formatMoney(r[key], r.currency_code)}</span>;
  };

export default function QuoteLinesPage() {
  return (
    <ResourcePage
      config={{
        path: "quote-lines", module: "qte", title: "Quote lines", noun: "quote line", icon: ListOrdered,
        subtitle: "What each quote offers. Lines are fixed once the quote is issued.",
        columns: [
          { key: "quote_no", label: "Quote", kind: "code" },
          { key: "line_no", label: "Line", kind: "number", sort: true },
          { key: "label", label: "Product" },
          { key: "quantity", label: "Quantity", kind: "number", sort: true },
          { key: "unit_price", label: "Unit price", sort: true, render: money("unit_price") },
          { key: "amount", label: "Amount", render: money("amount") },
          { key: "list_price", label: "List price", detail: true, render: money("list_price") },
          { key: "quote_status", label: "Status", kind: "status" },
        ],
        fields: [
          { name: "parent_id", label: "Quote", type: "ref", only: "create", from: { path: "/quotes?filter=status:DRAFT", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "quote_no" } },
          ...LINE_FIELDS("/products"),
        ],
        canEdit: (r) => ["DRAFT", "APPROVED"].includes(r.quote_status),
        detail: ({ row }) => <p className="text-sm"><RecordLink href={`/quotes?open=${row.parent_id}`}>{row.quote_no}</RecordLink></p>,
      }}
    />
  );
}
