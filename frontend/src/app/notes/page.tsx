"use client";

import React from "react";
import { StickyNote } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";
import { VISIBILITIES } from "@/lib/options";

export default function NotesPage() {
  return (
    <ResourcePage
      config={{
        path: "notes", module: "act", title: "Notes", noun: "note", icon: StickyNote,
        subtitle: "Internal notes never appear in anything sent to a customer.",
        columns: [
          { key: "body", label: "Note" },
          { key: "contact_name", label: "Contact" },
          { key: "visibility", label: "Visibility", kind: "status" },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [{ name: "visibility", label: "Visibility", options: VISIBILITIES }],
        fields: [
          { name: "contact_id", label: "Contact", type: "ref", only: "create", from: { path: "/contacts", label: (r) => `${r.full_name} · ${r.account_name}`, nameKey: "contact_name" } },
          { name: "body", label: "Note", type: "textarea" },
          { name: "visibility", label: "Visibility", type: "select", options: VISIBILITIES, initial: "INTERNAL" },
        ],
      }}
    />
  );
}
