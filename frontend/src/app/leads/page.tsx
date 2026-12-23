"use client";

import React from "react";
import { UserPlus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, RecordLink, ResourcePage, type Row } from "@/components/resource-page";
import { Reveal } from "@/components/reveal";
import { Badge } from "@/components/ui";
import { apiFetch, formatMoney, post } from "@/lib/api";
import { CURRENCIES, LEAD_STATUSES } from "@/lib/options";
import { STAGE_FIELD } from "@/lib/sales";

function LeadWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const q = row.qualification;
  const match = row.matched_contact;
  const act = (name: string) => (body: Record<string, unknown>) => post(`/leads/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const qualify = {
    label: "Qualify", submit: "Qualify", note: "A lead needs a recorded need, a reachable address and an active seller.", send: act("qualify"), onDone: reload,
    fields: [
      { name: "need", label: "Need", initial: q?.need },
      { name: "budget", label: "Budget", type: "decimal" as const, initial: q?.budget ?? "0" },
      { name: "currency", label: "Currency", type: "select" as const, options: CURRENCIES, initial: q?.currency ?? "USD" },
    ],
  };
  const disqualify = { label: "Disqualify", submit: "Disqualify", danger: true, send: act("disqualify"), onDone: reload, fields: [{ name: "reason", label: "Reason" }] };
  const convert = {
    label: "Convert to opportunity", submit: "Convert", send: act("convert"), onDone: reload,
    note: match ? "A verified contact with this address was found and is filled in below." : "No verified contact has this address. Choose the contact, or ask for it to be added first.",
    fields: [
      { name: "contact_id", label: "Contact", type: "ref" as const, initial: match?.id, initialLabel: match && `${match.full_name} · ${match.account_name}`, from: { path: "/contacts", label: (r: Row) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
      STAGE_FIELD,
      { name: "probability", label: "Probability (%)", type: "number" as const },
      { name: "amount", label: "Amount", type: "decimal" as const, initial: q?.budget },
      { name: "currency_code", label: "Currency", type: "select" as const, options: CURRENCIES, initial: q?.currency },
      { name: "close_date", label: "Expected close date", type: "date" as const },
    ],
  };
  const actions = row.status === "NEW" ? [qualify, disqualify] : row.status === "QUALIFIED" ? [convert] : [];
  return (
    <div className="space-y-4 text-sm">
      {!row.reachable && <p className="khmer-safe"><Badge tone="amber" dot>{tr("Not reachable")}</Badge> {tr("This address is not a valid email, phone or Telegram address.")}</p>}
      <Reveal path={`/leads/${row.id}`} module="lea" />
      {q && <p className="khmer-safe"><span className="text-muted-foreground">{tr("Need")}:</span> {q.need} · {formatMoney(q.budget, q.currency)}</p>}
      {row.conversion && (
        <p className="khmer-safe">
          <span className="text-muted-foreground">{tr("Opportunity")}:</span> <RecordLink href={`/opportunities?open=${row.conversion.opportunity_id}`}>{row.conversion.opportunity_no}</RecordLink> · {row.conversion.contact_name}
        </p>
      )}
      {actions.length > 0 && can("lea", "update") && <ActionForms key={row.status} actions={actions} />}
    </div>
  );
}

export default function LeadsPage() {
  const { user } = useAuth();
  const seller = user?.role === "SALES_REPRESENTATIVE";
  // A seller keeps their own leads; a manager gets the seller the routing rules suggest.
  const route = async (source: string) => {
    const r = await apiFetch<Row | null>(`/routing-rules/choose?source_id=${source}`);
    return r && { owner_id: { value: r.owner_id, label: `${r.owner_name} · ${r.branch_name}` } };
  };
  return (
    <ResourcePage
      config={{
        path: "leads", module: "lea", title: "Leads", noun: "lead", icon: UserPlus,
        subtitle: "New enquiries, from first contact to opportunity.",
        columns: [
          { key: "prospect_name", label: "Prospect", sort: true },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "source_label", label: "Source" },
          { key: "owner_name", label: "Owner" },
          { key: "score", label: "Score", kind: "number", sort: true },
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "doc_date", label: "Date", kind: "date", sort: true },
          { key: "channel_address", label: "Address", kind: "code", detail: true },
          { key: "notes", label: "Notes", detail: true },
          { key: "cancel_reason", label: "Reason", detail: true },
        ],
        filters: [{ name: "status", label: "Status", options: LEAD_STATUSES }],
        fields: [
          { name: "prospect_name", label: "Prospect" },
          { name: "source_id", label: "Source", type: "ref", only: "create", autofill: seller ? undefined : route, from: { path: "/sources?filter=active:true", label: (r) => String(r.label), nameKey: "source_label" } },
          { name: "owner_id", label: "Owner", type: "ref", from: { path: "/leads/owners", label: (r) => String(r.full_name), nameKey: "owner_name" }, ...(seller ? { initial: user.id, initialLabel: user.full_name } : {}) },
          { name: "channel_address", label: "Address", only: "create", help: "Email, phone number or Telegram username." },
          { name: "channel_address", label: "New address", only: "edit", optional: true, initial: "", help: "Leave empty to keep the current address." },
          { name: "country", label: "Country", type: "select", optional: true, options: [{ value: "KH", label: "Cambodia (+855)" }], help: "Needed for phone numbers written with a leading 0." },
          { name: "score", label: "Score", type: "number", initial: "50", help: "From 0 to 100." },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => ["NEW", "QUALIFIED"].includes(r.status),
        detail: (ctx) => <LeadWork {...ctx} />,
      }}
    />
  );
}
