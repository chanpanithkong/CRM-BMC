"use client";

import { GitMerge } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function MergesPage() {
  return (
    <ResourcePage
      config={{
        path: "merges", module: "acc", title: "Merges", noun: "merge", icon: GitMerge, history: false,
        subtitle: "Contacts that were combined. Start a merge from the account they belong to.",
        columns: [
          { key: "survivor_name", label: "Kept contact" },
          { key: "retired_name", label: "Retired contact" },
          { key: "reason", label: "Reason" },
          { key: "actor_name", label: "Merged by" },
          { key: "created_at", label: "Time", kind: "datetime", sort: true },
        ],
      }}
    />
  );
}
