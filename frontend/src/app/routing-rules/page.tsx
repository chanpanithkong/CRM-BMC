"use client";

import React from "react";
import { Route } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function RoutingRulesPage() {
  return (
    <ResourcePage
      config={{
        path: "routing-rules", module: "lea", title: "Routing rules", noun: "routing rule", icon: Route, search: false,
        subtitle: "The first rule with an active branch and seller decides where a new lead goes. Priority 1 comes first.",
        columns: [
          { key: "source_label", label: "Source" },
          { key: "priority", label: "Priority", kind: "number", sort: true },
          { key: "branch_name", label: "Branch" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "source_id", label: "Source", type: "ref", only: "create", from: { path: "/sources", label: (r) => String(r.label), nameKey: "source_label" } },
          { name: "branch_id", label: "Branch", type: "ref", from: { path: "/routing-rules/branches", label: (r) => `${r.branch_code} · ${r.city}`, nameKey: "branch_name" } },
          { name: "priority", label: "Priority", type: "number" },
        ],
      }}
    />
  );
}
