"use client";

import React, { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { QuoteWork } from "@/components/quote-work";
import { ResourcePage } from "@/components/resource-page";
import { Badge } from "@/components/ui";
import { apiFetch, daysAhead, formatMoney } from "@/lib/api";
import { CURRENCIES, QUOTE_STATUSES, YES_NO } from "@/lib/options";

export default function QuotesPage() {
  const { can } = useAuth();
  const [taxes, setTaxes] = useState<{ value: string; label: string }[]>([]);
  const mayWrite = can("qte", "update");
  useEffect(() => {
    if (!mayWrite) return;
    apiFetch<{ label: string; percent: string }[]>("/quotes/tax-codes")
      .then((found) => setTaxes(found.map((t) => ({ value: t.label, label: `${t.label} · ${t.percent}%` }))))
      .catch(() => setTaxes([]));
  }, [mayWrite]);
  return (
    <ResourcePage
      config={{
        path: "quotes", module: "qte", title: "Quotes", noun: "quote", icon: FileText,
        subtitle: "Offers for open deals. The discount comes off before tax, and an issued quote never changes.",
        columns: [
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "account_name", label: "Account" },
          { key: "discount_pct", label: "Discount", render: (r) => <span className="inline-flex items-center gap-1.5 whitespace-nowrap">{Number(r.discount_pct)}% {r.needs_approval && <Badge tone="amber">Needs approval</Badge>}</span> },
          { key: "net", label: "Net", render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.net, r.currency_code)}</span> },
          { key: "total", label: "Total", sort: true, render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.total, r.currency_code)}</span> },
          { key: "expires", label: "Expires", kind: "date", sort: true },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "doc_date", label: "Date", kind: "date", detail: true },
          { key: "exchange_rate", label: "KHR per USD", kind: "number", detail: true },
          { key: "notes", label: "Internal notes", detail: true },
        ],
        filters: [
          { name: "status", label: "Status", options: QUOTE_STATUSES },
          { name: "needs_approval", label: "Needs approval", options: YES_NO },
          { name: "awaiting_answer", label: "Awaiting an answer", options: YES_NO },
          { name: "currency_code", label: "Currency", options: CURRENCIES },
        ],
        fields: [
          { name: "opportunity_id", label: "Opportunity", type: "ref", only: "create", help: "The quote uses the currency of the deal. You add the lines next.", from: { path: "/opportunities?filter=status:OPEN", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "opportunity_no" } },
          { name: "discount_pct", label: "Discount (%)", type: "decimal", initial: "0" },
          { name: "tax_label", label: "Tax", type: "select", options: taxes },
          { name: "expires", label: "Expires", type: "date", initial: daysAhead(30), help: "The last day the customer can accept." },
          { name: "notes", label: "Internal notes", type: "textarea", optional: true, help: "Never shown to the customer." },
        ],
        openCreated: true,
        canEdit: (r) => r.is_current && ["DRAFT", "APPROVED"].includes(r.status),
        detail: (ctx) => <QuoteWork {...ctx} />,
      }}
    />
  );
}
