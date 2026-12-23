"use client";

import React from "react";
import { Megaphone } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";
import { YES_NO } from "@/lib/options";

export default function SourcesPage() {
  return (
    <ResourcePage
      config={{
        path: "sources", module: "lea", title: "Sources", noun: "source", icon: Megaphone,
        subtitle: "Where leads come from. A retired source keeps its history but takes no new leads.",
        columns: [
          { key: "source_code", label: "Source code", kind: "code", sort: true },
          { key: "label", label: "Name", sort: true },
          { key: "active", label: "Active", kind: "bool" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [{ name: "active", label: "Active", options: YES_NO }],
        fields: [
          { name: "source_code", label: "Source code", only: "create", help: "The code cannot be changed later." },
          { name: "label", label: "Name" },
          { name: "active", label: "Active", type: "bool", initial: true },
        ],
      }}
    />
  );
}
