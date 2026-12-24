"use client";

import React, { useState } from "react";
import { LifeBuoy, Lock } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { DeliveryNote } from "@/components/delivery-note";
import { type ActionContext, ActionForms, ErrorNote, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Badge, Button, cn } from "@/components/ui";
import { formatDateTime, post } from "@/lib/api";
import { CASE_STATUSES, HELD_BACK, labelIn, PRIORITIES, RESOLUTIONS, YES_NO } from "@/lib/options";

const NOTICES = [
  { value: "OPENED", label: "Confirmation that the case was opened" },
  { value: "RESOLVED", label: "Message that the case is resolved" },
];

function Conversation({ row, reload }: ActionContext) {
  const { tr, ts, can, user } = useAuth();
  const { busy, error, run } = useAction();
  const [text, setText] = useState("");
  const send = (visibility: string) =>
    run(async () => {
      await post("/replies", { case_id: row.id, author_id: user!.id, message: text, visibility });
      setText("");
      reload();
    });
  const delivery = (id: string) => row.messages.find((m: Row) => m.reply_id === id);
  const state = (m?: Row) => m && <span> · {ts(m.delivery_state)}{m.last_error ? ` (${tr(labelIn(HELD_BACK, m.last_error))})` : ""}</span>;
  return (
    <section className="space-y-3">
      <h4 className="text-sm font-semibold khmer-safe">{tr("Conversation")}</h4>
      <ol className="space-y-2">
        {row.replies.map((r: Row) => (
          <li key={r.id} className={cn("rounded-lg border p-3", r.visibility === "PRIVATE" ? "border-warning/40 bg-warning-soft/50" : "border-border")}>
            <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground khmer-safe">
              {r.visibility === "PRIVATE" && <span className="inline-flex items-center gap-1 text-warning"><Lock className="size-3" /> {tr("Private note")}</span>}
              {r.author_name} · {formatDateTime(r.created_at)}{state(delivery(r.id))}
            </p>
            <p className="mt-1 whitespace-pre-wrap khmer-safe">{r.message}</p>
          </li>
        ))}
        {row.replies.length === 0 && <li className="text-muted-foreground khmer-safe">{tr("No replies yet")}</li>}
      </ol>
      {can("sup", "create") && row.status !== "CLOSED" && (
        <div className="space-y-2">
          <ErrorNote>{error}</ErrorNote>
          <textarea aria-label={tr("Message")} rows={3} maxLength={255} value={text} onChange={(e) => setText(e.target.value)} className="w-full rounded-lg border border-input bg-card px-3 py-2 text-sm khmer-safe focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/25 focus-visible:outline-none" />
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={busy || !text.trim()} onClick={() => send("PUBLIC")}>{tr("Send to customer")}</Button>
            <Button size="sm" variant="outline" disabled={busy || !text.trim()} onClick={() => send("PRIVATE")}><Lock className="size-4" /> {tr("Save private note")}</Button>
          </div>
        </div>
      )}
      {row.messages.filter((m: Row) => !m.reply_id).map((m: Row) => (
        <p key={m.id} className="text-xs text-muted-foreground khmer-safe">{tr(labelIn(NOTICES, m.kind))}{state(m)}</p>
      ))}
    </section>
  );
}

function CaseWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const act = (name: string) => (body: Record<string, unknown>) => post(`/cases/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const may = can("sup", "update");
  return (
    <div className="space-y-5 text-sm">
      <DeliveryNote mode={row.message_service} />
      {row.escalations.length > 0 && (
        <p className="rounded-lg bg-danger-soft/70 px-3.5 py-2.5 text-danger khmer-safe">{tr("Escalated to level")} {row.escalations.at(-1).level} · {tr("The answer was due at")} {formatDateTime(row.due_at)}</p>
      )}
      {row.handoff && (
        <div className="space-y-2 rounded-lg border border-border p-4">
          <p className="khmer-safe">{tr(row.handoff.acknowledged ? "Onboarding acknowledged" : "This is the onboarding of a new agreement.")} {row.handoff.acknowledged && formatDateTime(row.handoff.acknowledged_at)}</p>
          {!row.handoff.acknowledged && row.handoff.mine && <ActionForms actions={[{ label: "Take over the onboarding", submit: "Take over the onboarding", fields: [], send: act("acknowledge"), onDone: reload }]} />}
        </div>
      )}
      <Conversation row={row} reload={reload} />
      {may && row.status === "OPEN" && (
        <ActionForms
          actions={[
            { label: "Resolve", submit: "Resolve", note: "The customer is told once.", fields: [{ name: "resolution_code", label: "Result", type: "select", options: RESOLUTIONS, initial: "SOLVED" }], send: act("resolve"), onDone: reload },
            ...(row.overdue && !row.escalations.length ? [{ label: "Escalate now", submit: "Escalate now", danger: true, fields: [], send: act("escalate"), onDone: reload }] : []),
          ]}
        />
      )}
      {may && row.status === "RESOLVED" && (
        <ActionForms
          actions={[
            { label: "Close case", submit: "Close case", note: "A closed case cannot be opened again.", fields: [], send: act("close"), onDone: reload },
            { label: "Reopen", submit: "Reopen", fields: [{ name: "reason", label: "Reason" }], send: act("reopen"), onDone: reload },
          ]}
        />
      )}
    </div>
  );
}

export default function CasesPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "cases", module: "sup", title: "Cases", noun: "case", icon: LifeBuoy, openCreated: true,
        subtitle: "Questions and problems from customers. Agents see their own cases and those without an owner.",
        columns: [
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "subject", label: "Subject", sort: true },
          { key: "contact_name", label: "Contact" },
          { key: "priority", label: "Priority", kind: "status" },
          { key: "assignee_name", label: "Owner", render: (r) => r.assignee_name ?? <Badge tone="amber">Unassigned</Badge> },
          { key: "due_at", label: "Answer due", sort: true, render: (r) => (r.first_reply ? tr("Answered") : <span className="inline-flex flex-wrap items-center gap-1.5">{formatDateTime(r.due_at)} {r.overdue && <Badge tone="rose">Overdue</Badge>}</span>) },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "queue_label", label: "Queue", detail: true },
          { key: "first_reply", label: "First answer at", kind: "datetime", detail: true },
          { key: "response_minutes", label: "Minutes to first answer", kind: "number", detail: true },
          { key: "resolution_code", label: "Result", detail: true, render: (r) => (r.resolution_code ? tr(labelIn(RESOLUTIONS, r.resolution_code)) : "—") },
          { key: "notes", label: "Notes", detail: true },
        ],
        filters: [
          { name: "status", label: "Status", options: CASE_STATUSES },
          { name: "priority", label: "Priority", options: PRIORITIES },
          { name: "overdue", label: "Overdue", options: YES_NO },
          { name: "unassigned", label: "Unassigned", options: YES_NO },
        ],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "queue_id", label: "Queue", type: "ref", from: { path: "/queues", label: (r) => String(r.label), nameKey: "queue_label" } },
          { name: "priority", label: "Priority", type: "select", options: PRIORITIES, initial: "NORMAL" },
          { name: "subject", label: "Subject", help: "The customer sees this." },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => r.status === "OPEN",
        detail: (ctx) => <CaseWork {...ctx} />,
      }}
    />
  );
}
