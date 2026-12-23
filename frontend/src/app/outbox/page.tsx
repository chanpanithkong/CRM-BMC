"use client";

import { Send } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function OutboxPage() {
  return (
    <ResourcePage
      config={{
        path: "outbox", module: "int", title: "Outbox", noun: "outbox event", icon: Send,
        subtitle: "Events waiting for a provider. An event stays pending until the provider confirms it.",
        columns: [
          { key: "event_key", label: "Event key", kind: "code", sort: true },
          { key: "provider", label: "Provider" },
          { key: "state", label: "Status", kind: "status" },
          { key: "attempts", label: "Attempts", kind: "number" },
          { key: "next_attempt_at", label: "Next attempt", kind: "datetime", sort: true },
          { key: "delivered_at", label: "Delivered", kind: "datetime" },
          { key: "payload_ref", label: "Payload reference", kind: "code", detail: true },
          { key: "last_error", label: "Last error", detail: true },
        ],
      }}
    />
  );
}
