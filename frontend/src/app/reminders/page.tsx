"use client";

import React from "react";
import { BellRing } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ActionForms, ResourcePage } from "@/components/resource-page";
import { patch } from "@/lib/api";
import { REMINDER_STATES } from "@/lib/options";

export default function RemindersPage() {
  const { user } = useAuth();
  const me = { initial: user?.id, initialLabel: user?.full_name };
  return (
    <ResourcePage
      config={{
        path: "reminders", module: "act", title: "Reminders", noun: "reminder", icon: BellRing, search: false,
        subtitle: "Each reminder is delivered once, as a notification. Completing a task cancels the rest.",
        columns: [
          { key: "task_subject", label: "Task" },
          { key: "fire_at", label: "Remind at", kind: "datetime", sort: true },
          { key: "recipient_name", label: "Recipient" },
          { key: "state", label: "Status", kind: "status" },
          { key: "sent_at", label: "Sent at", kind: "datetime" },
        ],
        filters: [{ name: "state", label: "Status", options: REMINDER_STATES }],
        fields: [
          { name: "task_id", label: "Task", type: "ref", only: "create", from: { path: "/tasks?filter=status:OPEN", label: (r) => `${r.doc_no} · ${r.subject}`, nameKey: "task_subject" } },
          { name: "fire_at", label: "Remind at", type: "datetime" },
          { name: "recipient_id", label: "Recipient", type: "ref", from: { path: "/tasks/owners", label: (r) => String(r.full_name), nameKey: "recipient_name" }, ...me },
        ],
        canEdit: (r) => r.state === "PENDING",
        detail: ({ row, reload }) =>
          row.state === "PENDING" ? (
            <ActionForms actions={[{ label: "Cancel reminder", submit: "Cancel reminder", danger: true, fields: [], send: () => patch(`/reminders/${row.id}`, { state: "CANCELLED", row_version: row.row_version }), onDone: reload }]} />
          ) : null,
      }}
    />
  );
}
