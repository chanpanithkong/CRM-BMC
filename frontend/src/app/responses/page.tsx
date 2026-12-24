"use client";

import React from "react";
import { MousePointerClick } from "lucide-react";
import { RESPONSE_OUTCOMES } from "@/lib/options";
import { ResourcePage } from "@/components/resource-page";

export default function ResponsesPage() {
  return (
    <ResourcePage
      config={{
        path: "responses", module: "mkt", title: "Responses", noun: "response", icon: MousePointerClick,
        subtitle: "What the message service reported. The same report counts once.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "campaign_no", label: "Campaign", kind: "code" },
          { key: "outcome", label: "Outcome", kind: "status", sort: true },
          { key: "created_at", label: "Received at", kind: "datetime", sort: true },
          { key: "event_key", label: "Event key", kind: "code", detail: true },
        ],
        filters: [
          { name: "outcome", label: "Outcome", options: RESPONSE_OUTCOMES },
        ],
        history: false,
      }}
    />
  );
}
