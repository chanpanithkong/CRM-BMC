"use client";

import React from "react";
import { ArrowLeftRight } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { YES_NO } from "@/lib/options";

export default function HandoffsPage() {
  return (
    <ResourcePage
      config={{
        path: "handoffs", module: "ren", title: "Handoffs", noun: "handoff", icon: ArrowLeftRight,
        subtitle: "Onboarding passed to a support agent when an agreement starts. The agent confirms it on the case.",
        columns: [
          { key: "agent_name", label: "Support agent" },
          { key: "agreement_no", label: "Agreement", render: (r) => <RecordLink href={`/agreements?open=${r.agreement_id}`}>{r.agreement_no}</RecordLink> },
          { key: "case_no", label: "Onboarding case", kind: "code" },
          { key: "acknowledged", label: "Acknowledged", kind: "bool", sort: true },
          { key: "acknowledged_at", label: "Acknowledged at", kind: "datetime" },
        ],
        filters: [
          { name: "acknowledged", label: "Acknowledged", options: YES_NO },
        ],
        search: false,
      }}
    />
  );
}
