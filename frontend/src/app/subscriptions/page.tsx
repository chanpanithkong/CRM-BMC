"use client";

import React from "react";
import { MailPlus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { CADENCES, labelIn, YES_NO } from "@/lib/options";
import { ResourcePage } from "@/components/resource-page";

export default function SubscriptionsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "subscriptions", module: "rpt", title: "Subscriptions", noun: "subscription", icon: MailPlus,
        subtitle: "Who receives a report regularly. Access is checked again before each delivery.",
        columns: [
          { key: "report_title", label: "Report" },
          { key: "user_name", label: "Recipient" },
          { key: "cadence", label: "How often", sort: true, render: (r) => tr(labelIn(CADENCES, r.cadence)) },
          { key: "active", label: "Active", kind: "bool" },
          { key: "last_sent_on", label: "Last sent", kind: "date" },
        ],
        filters: [
          { name: "cadence", label: "How often", options: CADENCES },
          { name: "active", label: "Active", options: YES_NO },
        ],
        fields: [
          { name: "report_id", label: "Report", type: "ref", only: "create", from: { path: "/reports", label: (r) => String(r.title), nameKey: "report_title" } },
          { name: "user_id", label: "Recipient", type: "ref", only: "create", from: { path: "/subscriptions/users", label: (r) => String(r.full_name), nameKey: "user_name" } },
          { name: "cadence", label: "How often", type: "select", options: CADENCES },
          { name: "active", label: "Active", type: "bool", only: "edit" },
        ],
        search: false,
      }}
    />
  );
}
