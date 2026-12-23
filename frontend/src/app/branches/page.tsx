"use client";

import { Building2 } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";
import { YES_NO } from "@/lib/options";

export default function BranchesPage() {
  return (
    <ResourcePage
      config={{
        path: "branches", module: "iam", title: "Branches", noun: "branch", icon: Building2,
        subtitle: "Offices of this workspace. Inactive branches receive no new assignments.",
        columns: [
          { key: "branch_code", label: "Branch code", kind: "code", sort: true },
          { key: "city", label: "City", sort: true },
          { key: "discount_limit_pct", label: "Discount limit (%)", kind: "number" },
          { key: "active", label: "Active", kind: "bool" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [{ name: "active", label: "Active", options: YES_NO }],
        fields: [
          { name: "branch_code", label: "Branch code", only: "create", help: "Up to 10 capital letters or digits. It appears in document numbers and cannot change." },
          { name: "city", label: "City" },
          { name: "discount_limit_pct", label: "Discount limit (%)", type: "decimal", initial: "5", help: "Quotes with a larger discount need approval from a manager who did not work on them." },
          { name: "active", label: "Active", type: "bool", initial: true },
        ],
      }}
    />
  );
}
