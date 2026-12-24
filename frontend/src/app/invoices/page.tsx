"use client";

import React, { useState } from "react";
import { ReceiptText } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ErrorNote, RecordLink, ResourcePage, useAction } from "@/components/resource-page";
import { Button, Input } from "@/components/ui";
import { formatMoney, post } from "@/lib/api";

const PROBLEMS: Record<string, string> = {
  UNKNOWN_DEAL: "It names no deal that was sent to billing.",
  NOT_ACCEPTED: "The quote was not accepted.",
  WRONG_REVISION: "It is for another revision of the quote.",
  WRONG_CURRENCY: "The currency differs from the accepted quote.",
  WRONG_TOTAL: "The total differs from the accepted quote.",
  SECOND_INVOICE: "Another invoice already exists for this quote.",
  CHANGED: "It was changed after it had matched.",
};

function Review({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [reason, setReason] = useState("");
  return (
    <div className="space-y-3 text-sm">
      {row.quote_id && (
        <p className="khmer-safe">
          <RecordLink href={`/quotes?open=${row.quote_id}`}>{row.quote_no}</RecordLink>{row.quote_total && ` · ${formatMoney(row.quote_total, row.currency)}`} · <RecordLink href={`/opportunities?open=${row.opportunity_id}`}>{row.opportunity_no}</RecordLink>
        </p>
      )}
      {row.problems.length > 0 && (
        <ul className="list-disc space-y-1 rounded-lg bg-warning-soft py-2.5 pr-3.5 pl-8 text-warning khmer-safe">
          {row.problems.map((p: string) => <li key={p}>{tr(PROBLEMS[p] ?? p)}</li>)}
        </ul>
      )}
      {row.status === "QUARANTINED" && can("qte", "approve") && (
        <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); run(() => post(`/invoices/${row.id}/resolve`, { row_version: row.row_version, resolution: reason }).then(reload)); }}>
          <ErrorNote>{error}</ErrorNote>
          <label htmlFor="resolution" className="block font-medium khmer-safe">{tr("What was decided")}</label>
          <Input id="resolution" required minLength={3} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
          <Button type="submit" size="sm" disabled={busy || reason.trim().length < 3}>{tr("Close the review")}</Button>
        </form>
      )}
    </div>
  );
}

export default function InvoicesPage() {
  return (
    <ResourcePage
      config={{
        path: "invoices", module: "qte", title: "External invoices", noun: "invoice", icon: ReceiptText,
        subtitle: "Invoices the billing system reported, compared with the quote the customer accepted.",
        columns: [
          { key: "external_id", label: "Invoice no.", kind: "code", sort: true },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "opportunity_no", label: "Deal", kind: "code" },
          { key: "total", label: "Total", render: (r) => formatMoney(r.total, r.currency) },
          { key: "revision", label: "Revision", kind: "number" },
          { key: "created_at", label: "Received", kind: "datetime", sort: true },
          { key: "provider", label: "Provider", detail: true },
          { key: "resolution", label: "What was decided", detail: true },
          { key: "resolved_by_name", label: "Reviewed by", detail: true },
          { key: "resolved_at", label: "Reviewed at", kind: "datetime", detail: true },
        ],
        filters: [{ name: "status", label: "Status", options: ["MATCHED", "QUARANTINED", "RESOLVED"].map((s) => ({ value: s, label: s })) }],
        detail: (ctx) => <Review key={ctx.row.id} {...ctx} />,
      }}
    />
  );
}
