"use client";

import React from "react";
import { Phone } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ResourcePage } from "@/components/resource-page";
import { CALL_OUTCOMES, labelIn } from "@/lib/options";

export default function CallsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "calls", module: "act", title: "Calls", noun: "call", icon: Phone, search: false, history: false,
        subtitle: "Calls made to contacts. A logged call cannot be changed.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "outcome", label: "Outcome", render: (r) => tr(labelIn(CALL_OUTCOMES, r.outcome)) },
          { key: "duration_seconds", label: "Duration (seconds)", kind: "number", sort: true },
          { key: "caller_name", label: "Logged by" },
          { key: "created_at", label: "Time", kind: "datetime", sort: true },
        ],
        filters: [{ name: "outcome", label: "Outcome", options: CALL_OUTCOMES }],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "outcome", label: "Outcome", type: "select", options: CALL_OUTCOMES, initial: "ANSWERED" },
          { name: "duration_seconds", label: "Duration (seconds)", type: "number", initial: "0" },
        ],
      }}
    />
  );
}
