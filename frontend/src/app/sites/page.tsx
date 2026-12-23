"use client";

import { MapPin } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function SitesPage() {
  return (
    <ResourcePage
      config={{
        path: "sites", module: "acc", title: "Sites", noun: "site", icon: MapPin,
        subtitle: "Places where an account operates.",
        columns: [
          { key: "street", label: "Street", sort: true },
          { key: "city", label: "City", sort: true },
          { key: "account_name", label: "Account" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "account_id", label: "Account", type: "ref", only: "create", from: { path: "/accounts", label: (r) => String(r.legal_name), nameKey: "account_name" } },
          { name: "street", label: "Street" },
          { name: "city", label: "City" },
        ],
      }}
    />
  );
}
