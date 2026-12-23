"use client";

import React from "react";
import { ListTodo } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, ResourcePage, type Row } from "@/components/resource-page";
import { Badge, statusTone } from "@/components/ui";
import { formatDateTime, post } from "@/lib/api";
import { TASK_STATUSES, YES_NO } from "@/lib/options";

const OWNERS = { path: "/tasks/owners", label: (r: Row) => String(r.full_name), nameKey: "owner_name" };

function TaskWork({ row, reload }: ActionContext) {
  const { tr, ts, can } = useAuth();
  const version = { row_version: row.row_version };
  return (
    <div className="space-y-4">
      {row.status === "OPEN" && can("act", "update") && (
        <ActionForms
          actions={[
            { label: "Complete", submit: "Complete", note: "Reminders not sent yet are cancelled.", fields: [], send: () => post(`/tasks/${row.id}/complete`, version), onDone: reload },
            {
              label: "Reschedule", submit: "Reschedule", note: "Coming reminders move by the same amount of time.",
              fields: [{ name: "due", label: "New due time", type: "datetime" }], send: (b) => post(`/tasks/${row.id}/reschedule`, { ...b, ...version }), onDone: reload,
            },
            {
              label: "Add reminder", submit: "Save", onDone: reload,
              fields: [
                { name: "fire_at", label: "Remind at", type: "datetime" },
                { name: "recipient_id", label: "Recipient", type: "ref", from: OWNERS, initial: row.owner_id, initialLabel: row.owner_name },
              ],
              send: (b) => post("/reminders", { ...b, task_id: row.id }),
            },
          ]}
        />
      )}
      {row.reminders?.length > 0 && (
        <section>
          <h4 className="mb-2 text-sm font-semibold khmer-safe">{tr("Reminders")}</h4>
          <ul className="divide-y divide-border rounded-lg border border-border text-sm">
            {row.reminders.map((r: Row) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                <span className="khmer-safe">{formatDateTime(r.fire_at)} · {r.recipient_name}</span>
                <Badge tone={statusTone(r.state)} dot>{ts(r.state)}</Badge>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

export default function TasksPage() {
  const { user } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "tasks", module: "act", title: "Tasks", noun: "task", icon: ListTodo,
        subtitle: "Work to do, earliest due first.",
        columns: [
          { key: "subject", label: "Subject", sort: true },
          { key: "due", label: "Due", sort: true, render: (r) => <span className={r.overdue ? "font-medium whitespace-nowrap text-danger" : "whitespace-nowrap"}>{formatDateTime(r.due)}</span> },
          { key: "contact_name", label: "Contact" },
          { key: "owner_name", label: "Owner" },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "doc_no", label: "Number", kind: "code", sort: true },
          { key: "notes", label: "Notes", detail: true },
          { key: "completed_at", label: "Completed at", kind: "datetime", detail: true },
        ],
        filters: [
          { name: "status", label: "Status", options: TASK_STATUSES },
          { name: "overdue", label: "Overdue", options: YES_NO },
        ],
        fields: [
          { name: "subject", label: "Subject" },
          { name: "contact_id", label: "Contact", type: "ref", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "due", label: "Due", type: "datetime", only: "create" },
          { name: "owner_id", label: "Owner", type: "ref", from: OWNERS, initial: user?.id, initialLabel: user?.full_name },
          { name: "notes", label: "Notes", type: "textarea", optional: true },
        ],
        canEdit: (r) => r.status === "OPEN",
        detail: (ctx) => <TaskWork {...ctx} />,
      }}
    />
  );
}
