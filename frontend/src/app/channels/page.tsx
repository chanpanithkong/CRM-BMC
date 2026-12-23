"use client";

import React from "react";
import { AtSign } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RecordLink, ResourcePage, type Row } from "@/components/resource-page";
import { Reveal } from "@/components/reveal";
import { labelIn, MEDIA, YES_NO } from "@/lib/options";

function ChannelMore({ row }: { row: Row }) {
  const { tr, can } = useAuth();
  return (
    <div className="space-y-3">
      {row.state !== "ERASED" && <Reveal path={`/channels/${row.id}`} module="acc" />}
      {can("cns") && <p className="text-sm"><RecordLink href={`/preferences?filter=channel_id:${row.id}`}>{tr("Preferences")}</RecordLink></p>}
    </div>
  );
}

export default function ChannelsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "channels", module: "acc", title: "Channels", noun: "channel", icon: AtSign,
        subtitle: "Ways to reach a contact. Pending addresses never receive promotions.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "medium", label: "Medium", sort: true, render: (r) => tr(labelIn(MEDIA, r.medium)) },
          { key: "address", label: "Address", kind: "code" },
          { key: "state", label: "Status", kind: "status" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [
          { name: "medium", label: "Medium", options: MEDIA },
          { name: "verified", label: "Verified", options: YES_NO },
        ],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "medium", label: "Medium", type: "select", options: MEDIA, only: "create" },
          { name: "country", label: "Country", type: "select", optional: true, options: [{ value: "KH", label: "Cambodia (+855)" }], help: "Needed for phone numbers written with a leading 0." },
          { name: "address", label: "Address", only: "create" },
          { name: "address", label: "New address", only: "edit", optional: true, initial: "", help: "Leave empty to keep the current address. A new address starts as pending." },
          { name: "verified", label: "Ownership verified", type: "bool" },
        ],
        canEdit: (r) => r.state !== "ERASED",
        detail: ({ row }) => <ChannelMore row={row} />,
      }}
    />
  );
}
