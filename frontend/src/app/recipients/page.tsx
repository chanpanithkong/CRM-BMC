"use client";

import React from "react";
import { MailCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { DELIVERY_STATES, HELD_BACK, labelIn, MEDIA } from "@/lib/options";
import { ResourcePage } from "@/components/resource-page";

export default function RecipientsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "recipients", module: "mkt", title: "Recipients", noun: "recipient", icon: MailCheck,
        subtitle: "Everyone a campaign was planned for. Sent and delivered are different things.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "address", label: "Address", kind: "code" },
          { key: "campaign_no", label: "Campaign", kind: "code" },
          { key: "delivery_state", label: "Delivery", kind: "status", sort: true },
          { key: "sent_at", label: "Sent at", kind: "datetime", sort: true },
          { key: "last_error", label: "Why it was held back or failed", render: (r) => (r.last_error ? tr(labelIn(HELD_BACK, r.last_error)) : "—") },
          { key: "medium", label: "Medium", detail: true, render: (r) => tr(labelIn(MEDIA, r.medium)) },
        ],
        filters: [
          { name: "delivery_state", label: "Delivery", options: DELIVERY_STATES },
        ],
      }}
    />
  );
}
