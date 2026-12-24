"use client";

import React, { useState } from "react";
import { BadgeCheck, Calculator, Copy, Link2, Pencil, Printer, Send, Trash2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, ErrorNote, type Field, FieldsForm, RecordLink, type Row, useAction } from "@/components/resource-page";
import { Badge, Button, statusTone } from "@/components/ui";
import { apiFetch, daysAhead, formatDateTime, formatMoney, patch, post } from "@/lib/api";
import { REVIEW_DECISIONS } from "@/lib/options";

/** Choosing a product suggests its list price. */
export const LINE_FIELDS = (products: string): Field[] => [
  {
    name: "product_id", label: "Product", type: "ref", only: "create",
    from: { path: products, label: (r) => `${r.sku} · ${r.label} · ${formatMoney(r.unit_price, r.currency)}`, nameKey: "label" },
    autofill: async (id) => ({ unit_price: { value: String((await apiFetch<Row>(`/products/${id}`)).unit_price) } }),
  },
  { name: "quantity", label: "Quantity", type: "number", initial: "1", help: "Whole numbers only." },
  { name: "unit_price", label: "Unit price", type: "decimal", help: "A price under the list price counts as discount." },
];

function Lines({ row, reload, editable }: ActionContext & { editable: boolean }) {
  const { tr } = useAuth();
  const { busy, error, run } = useAction();
  const [editing, setEditing] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const money = (v: string) => formatMoney(v, row.currency_code);
  const line = (row.lines as Row[]).find((x) => x.id === editing);
  const totals: [string, string][] = [
    [tr("Subtotal"), money(row.subtotal)],
    ...(Number(row.discount_pct) ? [[`${tr("Discount")} ${Number(row.discount_pct)}%`, money(String(Number(row.net) - Number(row.subtotal)))] as [string, string]] : []),
    [tr("Net"), money(row.net)],
    [`${row.tax_label} ${Number(row.tax_pct)}%`, money(row.tax)],
  ];
  return (
    <section className="space-y-3">
      <h4 className="text-sm font-semibold khmer-safe">{tr("Quote lines")}</h4>
      <ErrorNote>{error}</ErrorNote>
      <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={tr("Quote lines")}>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-xs text-muted-foreground khmer-safe">
              <th className="py-2 pr-2 text-left font-medium">{tr("Product")}</th>
              <th className="px-2 text-right font-medium">{tr("Quantity")}</th>
              <th className="px-2 text-right font-medium">{tr("Unit price")}</th>
              <th className="px-2 text-right font-medium">{tr("Amount")}</th>
              {editable && <th><span className="sr-only">{tr("Actions")}</span></th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {(row.lines as Row[]).map((x) => (
              <tr key={x.id}>
                <td className="py-2 pr-2 khmer-safe">{x.label}{Number(x.unit_price) < Number(x.list_price) && <span className="block text-xs text-warning khmer-safe">{tr("List price")}: {money(x.list_price)}</span>}</td>
                <td className="px-2 text-right tabular-nums">{x.quantity}</td>
                <td className="px-2 text-right whitespace-nowrap tabular-nums">{money(x.unit_price)}</td>
                <td className="px-2 text-right whitespace-nowrap tabular-nums">{money(x.amount)}</td>
                {editable && (
                  <td className="text-right whitespace-nowrap">
                    <Button variant="ghost" size="sm" disabled={busy} aria-label={tr("Edit")} onClick={() => (setAdding(false), setEditing(x.id))}><Pencil className="size-3.5" /></Button>
                    <Button variant="ghost" size="sm" disabled={busy} aria-label={tr("Remove")} onClick={() => run(() => post(`/quote-lines/${x.id}/remove`, { row_version: x.row_version }).then(reload))}><Trash2 className="size-3.5" /></Button>
                  </td>
                )}
              </tr>
            ))}
            {!row.lines.length && <tr><td colSpan={5} className="py-4 text-center text-muted-foreground khmer-safe">{tr("No lines yet")}</td></tr>}
          </tbody>
        </table>
      </div>
      {line && (
        <div className="rounded-lg border border-border p-4">
          <FieldsForm key={line.id} row={line} fields={LINE_FIELDS("").slice(1)} send={(body) => patch(`/quote-lines/${line.id}`, { ...body, row_version: line.row_version })} onCancel={() => setEditing(null)} onDone={() => (setEditing(null), reload())} />
        </div>
      )}
      {adding && (
        <div className="rounded-lg border border-border p-4">
          <FieldsForm fields={LINE_FIELDS(`/products?filter=currency:${row.currency_code}`)} submitLabel="Add line" send={(body) => post("/quote-lines", { ...body, parent_id: row.id })} onCancel={() => setAdding(false)} onDone={() => (setAdding(false), reload())} />
        </div>
      )}
      {editable && !adding && !line && <Button variant="outline" size="sm" onClick={() => setAdding(true)}>{tr("Add line")}</Button>}
      <dl className="ml-auto max-w-xs space-y-1 text-sm">
        {totals.map(([label, value]) => <div key={label} className="flex justify-between gap-4"><dt className="text-muted-foreground khmer-safe">{label}</dt><dd className="tabular-nums">{value}</dd></div>)}
        <div className="flex justify-between gap-4 border-t border-border pt-1 font-semibold"><dt className="khmer-safe">{tr("Total")}</dt><dd className="tabular-nums">{money(row.total)}</dd></div>
        {row.khr && <div className="flex justify-between gap-4 text-xs text-muted-foreground"><dt className="khmer-safe">{tr("In riel")}</dt><dd className="tabular-nums">{formatMoney(row.khr, "KHR")}</dd></div>}
      </dl>
    </section>
  );
}

/** SEC-30: the address is shown once; a new one replaces it. */
function CustomerLink({ row }: { row: Row }) {
  const { tr } = useAuth();
  const { busy, error, run } = useAction();
  const [link, setLink] = useState<{ url: string; expires_at: string } | null>(null);
  const [copied, setCopied] = useState(false);
  return (
    <div className="space-y-2">
      <Button size="sm" variant="outline" disabled={busy} onClick={() => run(async () => (setLink(await post(`/quotes/${row.id}/link`, { row_version: row.row_version })), setCopied(false)))}><Link2 className="size-4" /> {tr("Make a link for the customer")}</Button>
      <ErrorNote>{error}</ErrorNote>
      {link && (
        <div className="space-y-2 rounded-lg border border-border p-3 text-sm">
          <p className="khmer-safe">{tr("Send this link only to the customer: whoever has it can read and accept this quote until {until}. Earlier links stopped working.", { until: formatDateTime(link.expires_at) })}</p>
          <p className="flex flex-wrap items-center gap-2"><code className="min-w-0 flex-1 font-mono text-xs break-all select-all">{link.url}</code><Button size="sm" variant="outline" onClick={() => navigator.clipboard?.writeText(link.url).then(() => setCopied(true))}><Copy className="size-4" /> {tr(copied ? "Copied" : "Copy")}</Button></p>
        </div>
      )}
    </div>
  );
}

export function QuoteWork({ row, reload }: ActionContext) {
  const { tr, ts, can } = useAuth();
  const { busy, error, run } = useAction();
  const editable = row.is_current && ["DRAFT", "APPROVED"].includes(row.status);
  const mayWrite = can("qte", "update");
  const act = (name: string) => (body: Record<string, unknown>) => post(`/quotes/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const forms = [
    ...(editable && row.status === "DRAFT" && row.may_approve && row.lines.length
      ? [{
          label: "Review", submit: "Save decision", send: act("approve"), onDone: reload,
          fields: [
            { name: "decision", label: "Decision", type: "select", options: REVIEW_DECISIONS },
            { name: "reason", label: "Reason", optional: true, help: "Required when rejecting." },
          ] as Field[],
        }]
      : []),
    ...(row.is_current && row.status === "ISSUED" && mayWrite
      ? [
          {
            label: "Record acceptance", submit: "Record acceptance", send: act("accept"), onDone: reload, note: "The signature applies to this revision only.",
            fields: [{ name: "signer", label: "Signed by" }, { name: "evidence_ref", label: "Evidence reference", help: "Where the signed copy is kept, such as an order number." }] as Field[],
          },
          { label: "Record refusal", submit: "Record refusal", danger: true, send: act("decline"), onDone: reload, fields: [{ name: "reason", label: "Reason", optional: true }] as Field[] },
        ]
      : []),
    ...(row.is_current && !editable && can("qte", "create")
      ? [{
          label: "New revision", submit: "Create draft", send: act("revise"), onDone: reload, note: "Copies the lines and terms into a new draft. This revision stays as it is.",
          fields: [{ name: "expires", label: "Expires", type: "date", initial: daysAhead(30) }] as Field[],
        }]
      : []),
  ];
  return (
    <div className="space-y-5">
      {!row.is_current && <p className="rounded-lg bg-muted px-3.5 py-2.5 text-sm text-muted-foreground khmer-safe">{tr("Kept for the record: the deal is closed or a newer revision was issued.")}</p>}
      {row.needs_approval && (
        <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-sm text-warning khmer-safe">
          {tr("The discount is {given}% against the price list. Above {limit}% a manager who did not work on this quote must approve it.", { given: Number(row.effective_discount_pct), limit: Number(row.discount_limit_pct) })}
        </p>
      )}
      <Lines row={row} reload={reload} editable={editable && mayWrite} />
      <ErrorNote>{error}</ErrorNote>
      <div className="flex flex-wrap gap-2">
        {editable && mayWrite && (
          <>
            <Button size="sm" disabled={busy || row.needs_approval || !row.lines.length} onClick={() => run(() => act("issue")({}).then(reload))}><Send className="size-4" /> {tr("Issue to customer")}</Button>
            <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => act("calculate")({}).then(reload))}><Calculator className="size-4" /> {tr("Calculate again")}</Button>
          </>
        )}
        {!["DRAFT", "APPROVED"].includes(row.status) && <a href={`/quotes/${row.id}/offer`} target="_blank" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-input px-3 text-xs font-medium hover:bg-accent khmer-safe"><Printer className="size-4" /> {tr("Print offer")}</a>}
      </div>
      {row.is_current && row.status === "ISSUED" && mayWrite && <CustomerLink key={row.id} row={row} />}
      {forms.length > 0 && <ActionForms actions={forms} />}
      {(row.approvals as Row[]).map((a) => (
        <p key={a.id} className="flex flex-wrap items-center gap-2 text-sm khmer-safe">
          <BadgeCheck className="size-4 text-muted-foreground" /> <Badge tone={statusTone(a.decision)} dot>{ts(a.decision)}</Badge> {a.reviewer_name} · {formatDateTime(a.created_at)} · {formatMoney(a.total, row.currency_code)}{a.reason && ` · ${a.reason}`}
        </p>
      ))}
      {row.acceptance && <p className="text-sm khmer-safe">{tr("Signed by")}: <b>{row.acceptance.signer}</b> · {row.acceptance.evidence_ref} · {formatDateTime(row.acceptance.created_at)}</p>}
      <p className="flex flex-wrap gap-4 text-sm">
        <RecordLink href={`/opportunities?open=${row.opportunity_id}`}>{row.opportunity_no}</RecordLink>
        <RecordLink href={`/quotes?filter=opportunity_id:${row.opportunity_id}`}>{tr("All revisions")}</RecordLink>
      </p>
    </div>
  );
}
