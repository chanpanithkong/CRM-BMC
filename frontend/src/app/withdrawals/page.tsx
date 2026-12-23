"use client";

import React from "react";
import { Undo2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { labelIn, MEDIA, PURPOSES } from "@/lib/options";

export default function WithdrawalsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "withdrawals", module: "cns", title: "Withdrawals", noun: "withdrawal", icon: Undo2, history: false,
        subtitle: "Permissions people took back. These records cannot be changed.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "medium", label: "Medium", render: (r) => tr(labelIn(MEDIA, r.medium)) },
          { key: "purpose", label: "Purpose", render: (r) => tr(labelIn(PURPOSES, r.purpose)) },
          { key: "origin", label: "How it was received" },
          { key: "received", label: "Received at", kind: "datetime", sort: true },
        ],
        detail: ({ row }) => <p className="text-sm"><RecordLink href={`/preferences?open=${row.preference_id}`}>{tr("Open the preference")}</RecordLink></p>,
      }}
    />
  );
}
