"use client";

import { Percent } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

const today = () => new Date(Date.now() + 7 * 3_600_000).toISOString().slice(0, 10);

export default function TaxCodesPage() {
  return (
    <ResourcePage
      config={{
        path: "tax-codes", module: "aud", title: "Tax codes", noun: "tax code", icon: Percent,
        subtitle: "Tax percentages by date. Add a new version instead of changing a past one.",
        columns: [
          { key: "label", label: "Label", sort: true },
          { key: "percent", label: "Percent", kind: "number" },
          { key: "effective", label: "Effective from", kind: "date", sort: true },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        canEdit: (r) => r.effective >= today(),
        fields: [
          { name: "label", label: "Label", only: "create" },
          { name: "percent", label: "Percent", type: "decimal" },
          { name: "effective", label: "Effective from", type: "date", only: "create" },
        ],
      }}
    />
  );
}
