"use client";

import { Inbox } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function ReceiptsPage() {
  return (
    <ResourcePage
      config={{
        path: "receipts", module: "int", title: "Receipts", noun: "receipt", icon: Inbox, history: false,
        subtitle: "Events reported by providers. Each event is recorded once, even when it is sent again.",
        columns: [
          { key: "event_key", label: "Event key", kind: "code", sort: true },
          { key: "provider", label: "Provider" },
          { key: "received", label: "Received", kind: "datetime", sort: true },
        ],
      }}
    />
  );
}
