"use client";

import React from "react";
import { Flag } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";

export default function MilestonesPage() {
  return (
    <ResourcePage
      config={{
        path: "milestones", module: "ren", title: "Milestones", noun: "milestone", icon: Flag,
        subtitle: "Dates to remember during an agreement. The owner is told once on the day.",
        columns: [
          { key: "due_on", label: "Due", kind: "date", sort: true },
          { key: "label", label: "Milestone" },
          { key: "agreement_no", label: "Agreement", render: (r) => <RecordLink href={`/agreements?open=${r.agreement_id}`}>{r.agreement_no}</RecordLink> },
          { key: "owner_name", label: "Owner" },
          { key: "notified_at", label: "Owner told at", kind: "datetime" },
        ],
        fields: [
          { name: "agreement_id", label: "Agreement", type: "ref", only: "create", from: { path: "/agreements", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "agreement_no" } },
          { name: "label", label: "Milestone", optional: true },
          { name: "due_on", label: "Due", type: "date", help: "A new date is announced again." },
          { name: "owner_id", label: "Owner", type: "ref", from: { path: "/milestones/owners", label: (r) => String(r.full_name), nameKey: "owner_name" } },
        ],
      }}
    />
  );
}
