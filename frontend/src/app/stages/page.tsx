"use client";

import React from "react";
import { Milestone } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function StagesPage() {
  return (
    <ResourcePage
      config={{
        path: "stages", module: "opp", title: "Stages", noun: "stage", icon: Milestone,
        subtitle: "Steps of the sales process and the usual chance of winning at each.",
        columns: [
          { key: "label", label: "Name", sort: true },
          { key: "default_pct", label: "Default probability", sort: true, render: (r) => `${r.default_pct}%` },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "label", label: "Name" },
          { name: "default_pct", label: "Default probability", type: "number", help: "From 0 to 100." },
        ],
      }}
    />
  );
}
