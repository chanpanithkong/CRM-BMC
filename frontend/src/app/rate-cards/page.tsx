"use client";

import { Banknote } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

const today = () => new Date(Date.now() + 7 * 3_600_000).toISOString().slice(0, 10);

export default function RateCardsPage() {
  return (
    <ResourcePage
      config={{
        path: "rate-cards", module: "aud", title: "Rate cards", noun: "rate card", icon: Banknote, search: false,
        subtitle: "Riel per US dollar from a given date. Issued documents keep the rate they were issued with.",
        columns: [
          { key: "effective", label: "Effective from", kind: "date", sort: true },
          { key: "khr_per_usd", label: "KHR per USD", kind: "number" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        canEdit: (r) => r.effective >= today(),
        fields: [
          { name: "effective", label: "Effective from", type: "date", only: "create" },
          { name: "khr_per_usd", label: "KHR per USD", type: "decimal" },
        ],
      }}
    />
  );
}
