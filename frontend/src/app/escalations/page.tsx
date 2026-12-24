"use client";

import React from "react";
import { Siren } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";

export default function EscalationsPage() {
  return (
    <ResourcePage
      config={{
        path: "escalations", module: "sup", title: "Escalations", noun: "escalation", icon: Siren,
        subtitle: "Cases that passed a response deadline without a public answer.",
        columns: [
          { key: "level", label: "Level", kind: "number", sort: true },
          { key: "case_no", label: "Case", render: (r) => <RecordLink href={`/cases?open=${r.case_id}`}>{r.case_no}</RecordLink> },
          { key: "due_at", label: "Deadline", kind: "datetime", sort: true },
          { key: "created_at", label: "Recorded at", kind: "datetime", sort: true },
        ],
        history: false,
        search: false,
      }}
    />
  );
}
