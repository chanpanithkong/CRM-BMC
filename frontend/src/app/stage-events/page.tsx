"use client";

import React from "react";
import { History } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";

export default function StageEventsPage() {
  return (
    <ResourcePage
      config={{
        path: "stage-events", module: "opp", title: "Stage events", noun: "stage event", icon: History, search: false, history: false,
        subtitle: "When each deal changed stage. These records cannot be changed.",
        columns: [
          { key: "opportunity_no", label: "Opportunity", kind: "code" },
          { key: "stage_label", label: "Stage" },
          { key: "entered", label: "Entered", kind: "datetime", sort: true },
        ],
        detail: ({ row }) => <RecordLink href={`/opportunities?open=${row.opportunity_id}`}>{row.opportunity_no}</RecordLink>,
      }}
    />
  );
}
