"use client";

import React, { useEffect, useState } from "react";
import { FileCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, RecordLink, ResourcePage } from "@/components/resource-page";
import { Badge } from "@/components/ui";
import { apiFetch, formatDate, formatMoney, post } from "@/lib/api";
import { AGREEMENT_STATUSES } from "@/lib/options";

function AgreementWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const [queues, setQueues] = useState<{ value: string; label: string }[] | null>(null);
  const act = (name: string) => (body: Record<string, unknown>) => post(`/agreements/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const may = can("ren", "update");
  const waiting = may && row.status === "DRAFT" && row.opportunity_status === "WON";
  useEffect(() => {
    if (waiting) apiFetch<{ id: string; label: string; owner_name: string }[]>("/agreements/queues").then((q) => setQueues(q.map((x) => ({ value: x.id, label: `${x.label} · ${x.owner_name}` })))).catch(() => setQueues([]));
  }, [waiting]);
  return (
    <div className="space-y-4 text-sm">
      <p className="flex flex-wrap gap-4">
        <RecordLink href={`/opportunities?open=${row.opportunity_id}`}>{row.opportunity_no}</RecordLink>
        <RecordLink href={`/milestones?filter=agreement_id:${row.id}`}>{tr("Milestones")}</RecordLink>
        <RecordLink href={`/surveys?filter=agreement_id:${row.id}`}>{tr("Surveys")}</RecordLink>
      </p>
      {row.status === "DRAFT" && row.opportunity_status !== "WON" && <p className="text-muted-foreground khmer-safe">{tr("The deal must be won before the agreement can start.")}</p>}
      {row.handoff && <p className="khmer-safe">{tr("Onboarding")}: {row.handoff.agent_name} · {tr(row.handoff.acknowledged ? "Acknowledged" : "Not acknowledged yet")}</p>}
      {row.renewal && <p className="khmer-safe">{tr("Renewal deal")}: <RecordLink href={`/opportunities?open=${row.renewal.opportunity_id}`}>{row.renewal.opportunity_no}</RecordLink></p>}
      {row.status === "ACTIVE" && !row.renewal && !row.can_renew && <p className="text-muted-foreground khmer-safe">{tr("The renewal deal is created by itself on")} {formatDate(row.notice_date)}</p>}
      {waiting && queues?.length === 0 && <p className="text-warning khmer-safe">{tr("No support queue of this branch can take the onboarding now.")}</p>}
      {waiting && !!queues?.length && (
        <ActionForms
          actions={[{
            label: "Activate", submit: "Activate", note: "Starts the agreement and opens an onboarding case for a support agent.", send: act("activate"), onDone: reload,
            fields: [{ name: "queue_id", label: "Onboarding queue", type: "select", options: queues, initial: queues[0].value }],
          }]}
        />
      )}
      {may && row.can_renew && <ActionForms actions={[{ label: "Create renewal deal", submit: "Create renewal deal", fields: [], send: act("renew"), onDone: reload }]} />}
    </div>
  );
}

export default function AgreementsPage() {
  return (
    <ResourcePage
      config={{
        path: "agreements", module: "ren", title: "Agreements", noun: "agreement", icon: FileCheck, openCreated: true,
        subtitle: "What customers signed up for and until when. A renewal deal is prepared before each one ends.",
        columns: [
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "account_name", label: "Account" },
          { key: "starts", label: "Starts", kind: "date", sort: true },
          { key: "ends", label: "Ends", sort: true, render: (r) => <span className="inline-flex flex-wrap items-center gap-1.5 whitespace-nowrap">{formatDate(r.ends)} {r.days_left !== null && r.days_left <= 30 && <Badge tone="amber">Ends soon</Badge>}</span> },
          { key: "annual_amount", label: "Amount per year", sort: true, render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.annual_amount, r.currency_code)}</span> },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "owner_name", label: "Owner", detail: true },
          { key: "notes", label: "Notes", detail: true },
        ],
        filters: [{ name: "status", label: "Status", options: AGREEMENT_STATUSES }],
        fields: [
          { name: "opportunity_id", label: "Deal", type: "ref", only: "create", from: { path: "/opportunities?filter=status:WON", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "opportunity_no" } },
          { name: "starts", label: "Starts", type: "date" },
          { name: "ends", label: "Ends", type: "date" },
          { name: "annual_amount", label: "Amount per year", type: "decimal", help: "In the currency of the deal." },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => r.status === "DRAFT",
        detail: (ctx) => <AgreementWork {...ctx} />,
      }}
    />
  );
}
