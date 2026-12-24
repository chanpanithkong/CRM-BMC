"use client";

import React from "react";
import { Goal } from "lucide-react";
import { formatMoney } from "@/lib/api";
import { CURRENCIES } from "@/lib/options";
import { ResourcePage } from "@/components/resource-page";

export default function SalesTargetsPage() {
  return (
    <ResourcePage
      config={{
        path: "targets-sales", module: "rpt", title: "Sales targets", noun: "sales target", icon: Goal,
        subtitle: "The amount each seller should win in a month, by currency.",
        columns: [
          { key: "owner_name", label: "Seller" },
          { key: "period", label: "Month", sort: true, render: (r) => r.period.slice(0, 7) },
          { key: "quota", label: "Target", sort: true, render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.quota, r.currency)}</span> },
        ],
        filters: [
          { name: "currency", label: "Currency", options: CURRENCIES },
        ],
        fields: [
          { name: "owner_id", label: "Seller", type: "ref", only: "create", from: { path: "/reports/sellers", label: (r) => String(r.full_name), nameKey: "owner_name" } },
          { name: "period", label: "Month", type: "date", only: "create", help: "Any day of the month." },
          { name: "quota", label: "Target", type: "decimal" },
          { name: "currency", label: "Currency", type: "select", options: CURRENCIES, only: "create", initial: "USD" },
        ],
        search: false,
      }}
    />
  );
}
