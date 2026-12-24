"use client";

import React from "react";
import { ChartPie } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function AttributionsPage() {
  return (
    <ResourcePage
      config={{
        path: "attributions", module: "rpt", title: "Campaign credit", noun: "campaign credit", icon: ChartPie,
        subtitle: "How much each campaign contributed to a deal. All campaigns of one deal share at most 100%.",
        columns: [
          { key: "opportunity_no", label: "Deal", kind: "code" },
          { key: "campaign_no", label: "Campaign", kind: "code" },
          { key: "weight", label: "Share", sort: true, render: (r) => `${r.weight}%` },
        ],
        fields: [
          { name: "opportunity_id", label: "Deal", type: "ref", only: "create", from: { path: "/attributions/deals", label: (r) => String(r.doc_no), nameKey: "opportunity_no" } },
          { name: "campaign_id", label: "Campaign", type: "ref", only: "create", from: { path: "/attributions/campaigns", label: (r) => String(r.doc_no), nameKey: "campaign_no" } },
          { name: "weight", label: "Share (%)", type: "number" },
        ],
        search: false,
      }}
    />
  );
}
