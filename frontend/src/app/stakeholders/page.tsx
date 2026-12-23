"use client";

import React from "react";
import { UsersRound } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ResourcePage } from "@/components/resource-page";
import { INFLUENCES, labelIn } from "@/lib/options";

export default function StakeholdersPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "stakeholders", module: "opp", title: "Stakeholders", noun: "stakeholder", icon: UsersRound, search: false,
        subtitle: "People who influence each deal.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "influence", label: "Influence", sort: true, render: (r) => tr(labelIn(INFLUENCES, r.influence)) },
          { key: "opportunity_no", label: "Opportunity", kind: "code" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [{ name: "influence", label: "Influence", options: INFLUENCES }],
        fields: [
          { name: "opportunity_id", label: "Opportunity", type: "ref", only: "create", from: { path: "/opportunities", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "opportunity_no" } },
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "influence", label: "Influence", type: "select", options: INFLUENCES },
        ],
      }}
    />
  );
}
