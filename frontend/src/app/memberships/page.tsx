"use client";

import { IdCard } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ResourcePage } from "@/components/resource-page";
import { roleLabel, ROLES, YES_NO } from "@/lib/options";

export default function MembershipsPage() {
  const { user, tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "memberships", module: "iam", title: "Memberships", noun: "membership", icon: IdCard, search: false,
        subtitle: "Which branch a user works in, and with which role. A change signs the user out.",
        columns: [
          { key: "user_name", label: "User" },
          { key: "branch_code", label: "Branch", kind: "code" },
          { key: "role", label: "Role", sort: true, render: (r) => <span className="khmer-safe">{tr(roleLabel(r.role))}</span> },
          { key: "active", label: "Active", kind: "bool" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [
          { name: "role", label: "Role", options: ROLES },
          { name: "active", label: "Active", options: YES_NO },
        ],
        canEdit: (r) => r.user_id !== user?.id,
        fields: [
          { name: "user_id", label: "User", type: "ref", only: "create", from: { path: "/users?filter=active:true", label: (r) => `${r.full_name} (${r.login_email})`, nameKey: "user_name" } },
          { name: "branch_id", label: "Branch", type: "ref", only: "create", from: { path: "/branches?filter=active:true", label: (r) => `${r.branch_code} · ${r.city}`, nameKey: "branch_code" } },
          { name: "role", label: "Role", type: "select", options: ROLES },
          { name: "active", label: "Active", type: "bool", initial: true },
        ],
      }}
    />
  );
}
