"use client";

import { Landmark } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function TenantsPage() {
  return (
    <ResourcePage
      config={{
        path: "tenants", module: "iam", title: "Tenants", noun: "tenant", icon: Landmark, search: false, history: false,
        subtitle: "The workspace you are signed in to. Operators create new workspaces from the server.",
        columns: [
          { key: "slug", label: "Workspace", kind: "code" },
          { key: "display_name", label: "Display name" },
          { key: "active", label: "Active", kind: "bool" },
          { key: "created_at", label: "Created", kind: "datetime" },
        ],
      }}
    />
  );
}
