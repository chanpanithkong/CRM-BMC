"use client";

import React from "react";
import { ReceiptText } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { labelIn, MEDIA, PURPOSES } from "@/lib/options";

export default function ProofsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "proofs", module: "cns", title: "Proofs", noun: "proof", icon: ReceiptText, history: false,
        subtitle: "Evidence of each permission. It counts only for the address and purpose it was given for, and cannot be changed.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "medium", label: "Medium", render: (r) => tr(labelIn(MEDIA, r.medium)) },
          { key: "purpose", label: "Purpose", render: (r) => tr(labelIn(PURPOSES, r.purpose)) },
          { key: "evidence_ref", label: "Evidence reference" },
          { key: "captured", label: "Captured at", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "preference_id", label: "Preference", type: "ref", from: { path: "/preferences", label: (r) => `${r.contact_name} · ${r.address ?? "—"} · ${tr(labelIn(PURPOSES, r.purpose))}`, nameKey: "contact_name" } },
          { name: "evidence_ref", label: "Evidence reference", help: "Where the permission can be checked, such as a form number." },
          { name: "captured", label: "Captured at", type: "datetime", help: "Phnom Penh time" },
        ],
        canEdit: () => false,
        detail: ({ row }) => <p className="text-sm"><RecordLink href={`/preferences?open=${row.preference_id}`}>{tr("Open the preference")}</RecordLink></p>,
      }}
    />
  );
}
