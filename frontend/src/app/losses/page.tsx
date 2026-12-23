"use client";

import React from "react";
import { CircleX } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function LossesPage() {
  return (
    <ResourcePage
      config={{
        path: "losses", module: "opp", title: "Losses", noun: "loss", icon: CircleX,
        subtitle: "Why deals were lost. Recording a loss closes the deal.",
        columns: [
          { key: "opportunity_no", label: "Opportunity", kind: "code" },
          { key: "reason", label: "Reason" },
          { key: "competitor", label: "Competitor", sort: true },
          { key: "created_at", label: "Lost at", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "opportunity_id", label: "Opportunity", type: "ref", only: "create", from: { path: "/opportunities?filter=status:OPEN", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "opportunity_no" } },
          { name: "reason", label: "Reason" },
          { name: "competitor", label: "Competitor", help: "Enter Unknown if you do not know." },
        ],
      }}
    />
  );
}
