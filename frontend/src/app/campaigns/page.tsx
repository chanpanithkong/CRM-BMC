"use client";

import React from "react";
import { Rocket } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { DeliveryNote } from "@/components/delivery-note";
import { type ActionContext, ActionForms, RecordLink, ResourcePage } from "@/components/resource-page";
import { formatDateTime, formatMoney, post } from "@/lib/api";
import { CAMPAIGN_STATUSES, CURRENCIES } from "@/lib/options";

const FIGURES = [
  { key: "planned", label: "Planned" }, { key: "waiting", label: "Waiting" }, { key: "attempted", label: "Sent" },
  { key: "delivered", label: "Delivered" }, { key: "bounced", label: "Bounced" }, { key: "held_back", label: "Held back" },
];

function CampaignWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const act = (name: string) => (body: Record<string, unknown>) => post(`/campaigns/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const due = new Date(row.launch_at) <= new Date();
  return (
    <div className="space-y-4 text-sm">
      <DeliveryNote mode={row.message_service} />
      {row.status !== "DRAFT" && (
        <>
          <dl className="grid grid-cols-3 gap-3 sm:grid-cols-6">
            {FIGURES.map(({ key, label }) => (
              <div key={key} className="rounded-lg border border-border p-3">
                <dt className="text-xs text-muted-foreground khmer-safe">{tr(label)}</dt>
                <dd className="text-lg font-semibold tabular-nums">{row.counts[key]}</dd>
              </div>
            ))}
          </dl>
          <p className="flex flex-wrap gap-4">
            <RecordLink href={`/recipients?filter=campaign_id:${row.id}`}>{tr("Recipients")}</RecordLink>
            {row.responses?.OPENED > 0 && <span className="khmer-safe">{tr("Opened")}: {row.responses.OPENED}</span>}
            {row.responses?.CLICKED > 0 && <span className="khmer-safe">{tr("Clicked")}: {row.responses.CLICKED}</span>}
          </p>
        </>
      )}
      {row.status === "DRAFT" && can("mkt", "update") && (
        <ActionForms
          actions={[{
            label: "Schedule", submit: "Schedule", fields: [], send: act("schedule"), onDone: reload,
            note: "Fixes the message and the recipients: one per address, only people who agreed to promotions. It starts by itself at the launch time.",
          }]}
        />
      )}
      {row.status === "SCHEDULED" && !due && <p className="text-muted-foreground khmer-safe">{tr("Starts by itself at")} {formatDateTime(row.launch_at)}</p>}
      {row.status === "SCHEDULED" && due && can("mkt", "manage") && (
        <ActionForms actions={[{ label: "Launch now", submit: "Launch now", fields: [], send: act("launch"), onDone: reload, note: "Permission is checked again for every message just before it is sent." }]} />
      )}
      {row.status === "RUNNING" && can("mkt", "update") && (
        <ActionForms actions={[{ label: "Stop sending", submit: "Stop sending", danger: true, fields: [], send: act("finish"), onDone: reload, note: "Messages that have not been sent yet will not be sent. This cannot be undone." }]} />
      )}
    </div>
  );
}

export default function CampaignsPage() {
  return (
    <ResourcePage
      config={{
        path: "campaigns", module: "mkt", title: "Campaigns", noun: "campaign", icon: Rocket, openCreated: true,
        subtitle: "One message to a group of people who agreed to receive promotions.",
        columns: [
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "template_subject", label: "Subject" },
          { key: "segment_label", label: "Segment" },
          { key: "launch_at", label: "Launch time", kind: "datetime", sort: true },
          { key: "delivered", label: "Delivered / sent", render: (r) => <span className="tabular-nums">{r.counts.delivered} / {r.counts.attempted}</span> },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "budget", label: "Budget", detail: true, render: (r) => formatMoney(r.budget, r.currency_code) },
          { key: "completed_at", label: "Completed at", kind: "datetime", detail: true },
          { key: "notes", label: "Notes", detail: true },
        ],
        filters: [{ name: "status", label: "Status", options: CAMPAIGN_STATUSES }],
        fields: [
          { name: "segment_id", label: "Segment", type: "ref", from: { path: "/segments", label: (r) => String(r.label), nameKey: "segment_label" } },
          { name: "template_id", label: "Template", type: "ref", from: { path: "/templates", label: (r) => `${r.subject} · ${r.locale}`, nameKey: "template_subject" } },
          { name: "launch_at", label: "Launch time", type: "datetime", help: "Nothing is sent before this time." },
          { name: "budget", label: "Budget", type: "decimal" },
          { name: "currency_code", label: "Currency", type: "select", options: CURRENCIES, initial: "USD" },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => r.status === "DRAFT" || r.status === "SCHEDULED",
        detail: (ctx) => <CampaignWork {...ctx} />,
      }}
    />
  );
}
