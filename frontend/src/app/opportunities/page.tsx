"use client";

import React, { useEffect, useState } from "react";
import { Handshake, TrendingUp } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, RecordLink, ResourcePage } from "@/components/resource-page";
import { StatCard } from "@/components/ui";
import { apiFetch, formatMoney, post } from "@/lib/api";
import { CURRENCIES, DEAL_STATUSES } from "@/lib/options";
import { STAGE_FIELD } from "@/lib/sales";

interface Total {
  currency_code: string;
  deals: number;
  amount: string;
  weighted_amount: string;
}

function Forecast({ version }: { version: number }) {
  const { tr } = useAuth();
  const [totals, setTotals] = useState<Total[]>([]);
  useEffect(() => {
    apiFetch<Total[]>("/opportunities/forecast").then(setTotals).catch(() => setTotals([]));
  }, [version]);
  if (!totals.length) return null;
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {totals.map((t) => (
        <StatCard key={t.currency_code} label={`${tr("Weighted forecast")} (${t.currency_code})`} value={formatMoney(t.weighted_amount, t.currency_code)} icon={<TrendingUp className="size-4" />} subvalue={`${tr("Open deals")}: ${t.deals} · ${formatMoney(t.amount, t.currency_code)}`} />
      ))}
    </div>
  );
}

function DealWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const act = (name: string) => (body: Record<string, unknown>) => post(`/opportunities/${row.id}/${name}`, { ...body, row_version: row.row_version });
  return (
    <div className="space-y-4 text-sm">
      {row.loss && <p className="khmer-safe"><span className="text-muted-foreground">{tr("Loss reason")}:</span> {row.loss.reason} · {row.loss.competitor}</p>}
      <p className="flex flex-wrap gap-4">
        <RecordLink href={`/stage-events?filter=opportunity_id:${row.id}`}>{tr("Stage events")}</RecordLink>
        <RecordLink href={`/stakeholders?filter=opportunity_id:${row.id}`}>{tr("Stakeholders")}</RecordLink>
        {can("qte") && <RecordLink href={`/quotes?filter=opportunity_id:${row.id}`}>{tr("Quotes")}</RecordLink>}
      </p>
      {row.status === "OPEN" && can("opp", "update") && (
        <ActionForms
          actions={[
            { label: "Mark as won", submit: "Mark as won", note: "Needs the newest issued quote to be accepted. Billing is told once.", fields: [], send: act("win"), onDone: reload },
            {
              label: "Mark as lost", submit: "Mark as lost", danger: true, send: act("lose"), onDone: reload,
              fields: [{ name: "reason", label: "Reason" }, { name: "competitor", label: "Competitor", optional: true }],
            },
          ]}
        />
      )}
    </div>
  );
}

export default function OpportunitiesPage() {
  const { user } = useAuth();
  const seller = user?.role === "SALES_REPRESENTATIVE";
  return (
    <ResourcePage
      config={{
        path: "opportunities", module: "opp", title: "Opportunities", noun: "opportunity", icon: Handshake,
        subtitle: "Deals in progress. The weighted amount is the amount times the probability; closed deals count as zero.",
        summary: (version) => <Forecast version={version} />,
        columns: [
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "account_name", label: "Account" },
          { key: "stage_label", label: "Stage" },
          { key: "amount", label: "Amount", sort: true, render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.amount, r.currency_code)}</span> },
          { key: "probability", label: "Probability", sort: true, render: (r) => `${r.probability}%` },
          { key: "weighted_amount", label: "Weighted amount", render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.weighted_amount, r.currency_code)}</span> },
          { key: "close_date", label: "Expected close date", kind: "date", sort: true },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "contact_name", label: "Contact", detail: true },
          { key: "owner_name", label: "Owner", detail: true },
          { key: "source_label", label: "Source", detail: true },
          { key: "notes", label: "Notes", detail: true },
        ],
        filters: [
          { name: "status", label: "Status", options: DEAL_STATUSES },
          { name: "currency_code", label: "Currency", options: CURRENCIES },
        ],
        fields: [
          { name: "account_id", label: "Account", type: "ref", only: "create", from: { path: "/accounts", label: (r) => String(r.legal_name), nameKey: "account_name" } },
          { name: "contact_id", label: "Contact", type: "ref", help: "Must belong to the same account.", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "owner_id", label: "Owner", type: "ref", from: { path: "/opportunities/owners", label: (r) => String(r.full_name), nameKey: "owner_name" }, ...(seller ? { initial: user.id, initialLabel: user.full_name } : {}) },
          STAGE_FIELD,
          { name: "probability", label: "Probability (%)", type: "number" },
          { name: "amount", label: "Amount", type: "decimal" },
          { name: "currency_code", label: "Currency", type: "select", options: CURRENCIES, initial: "USD" },
          { name: "close_date", label: "Expected close date", type: "date" },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => r.status === "OPEN",
        detail: (ctx) => <DealWork {...ctx} />,
      }}
    />
  );
}
