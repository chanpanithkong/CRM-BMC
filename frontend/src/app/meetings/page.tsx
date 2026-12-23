"use client";

import React from "react";
import { CalendarClock } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

export default function MeetingsPage() {
  return (
    <ResourcePage
      config={{
        path: "meetings", module: "act", title: "Meetings", noun: "meeting", icon: CalendarClock, search: false,
        subtitle: "Meetings with contacts, in Phnom Penh time.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "starts", label: "Starts", kind: "datetime", sort: true },
          { key: "ends", label: "Ends", kind: "datetime", sort: true },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "starts", label: "Starts", type: "datetime" },
          { name: "ends", label: "Ends", type: "datetime" },
        ],
      }}
    />
  );
}
