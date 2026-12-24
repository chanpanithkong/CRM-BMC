"use client";

import React from "react";
import { AlarmClock } from "lucide-react";
import { PRIORITIES } from "@/lib/options";
import { ResourcePage } from "@/components/resource-page";

export default function TargetsPage() {
  return (
    <ResourcePage
      config={{
        path: "targets", module: "sup", title: "Response targets", noun: "response target", icon: AlarmClock,
        subtitle: "How soon a first public answer is due, by queue and priority. Time counts day and night.",
        columns: [
          { key: "queue_label", label: "Queue" },
          { key: "priority", label: "Priority", kind: "status", sort: true },
          { key: "minutes", label: "Minutes", kind: "number", sort: true },
        ],
        filters: [
          { name: "priority", label: "Priority", options: PRIORITIES },
        ],
        fields: [
          { name: "queue_id", label: "Queue", type: "ref", only: "create", from: { path: "/queues", label: (r) => String(r.label), nameKey: "queue_label" } },
          { name: "priority", label: "Priority", type: "select", options: PRIORITIES, only: "create" },
          { name: "minutes", label: "Minutes", type: "number", help: "Cases that are already open keep their deadline." },
        ],
        search: false,
      }}
    />
  );
}
