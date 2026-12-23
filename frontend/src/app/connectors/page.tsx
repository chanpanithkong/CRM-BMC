"use client";

import { Plug } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ResourcePage } from "@/components/resource-page";
import { CONNECTOR_PURPOSES, labelIn } from "@/lib/options";

export default function ConnectorsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "connectors", module: "int", title: "Connectors", noun: "connector", icon: Plug,
        subtitle: "Outside systems this workspace exchanges events with.",
        columns: [
          { key: "provider", label: "Provider", sort: true },
          { key: "purpose", label: "Used for", render: (r) => tr(labelIn(CONNECTOR_PURPOSES, r.purpose)) },
          { key: "secret_ref", label: "Secret reference", kind: "code" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "provider", label: "Provider" },
          { name: "purpose", label: "Used for", type: "select", options: CONNECTOR_PURPOSES, initial: "OTHER" },
          { name: "secret_ref", label: "Secret reference", type: "password", only: "create", help: "Where the credential is kept, such as a vault path. It is never shown again." },
          { name: "secret_ref", label: "New secret reference", type: "password", only: "edit", optional: true, help: "Leave empty to keep the current one." },
        ],
      }}
    />
  );
}
