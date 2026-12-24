"use client";

import React from "react";
import { Layers } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function QueuesPage() {
  return (
    <ResourcePage
      config={{
        path: "queues", module: "sup", title: "Queues", noun: "queue", icon: Layers,
        subtitle: "Where cases arrive. New cases go to the owner of the queue.",
        columns: [
          { key: "label", label: "Queue", sort: true },
          { key: "owner_name", label: "Owner" },
          { key: "owner_available", label: "Can take new cases", kind: "bool" },
          { key: "created_at", label: "Created", kind: "datetime", detail: true },
        ],
        fields: [
          { name: "label", label: "Queue" },
          { name: "owner_id", label: "Owner", type: "ref", help: "Open cases move to a new owner.", from: { path: "/queues/owners", label: (r) => String(r.full_name), nameKey: "owner_name" } },
        ],
      }}
    />
  );
}
