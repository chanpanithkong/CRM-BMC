"use client";

import React from "react";
import Link from "next/link";
import { Contact, Download } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { downloadFile } from "@/lib/api";
import { labelIn, LANGUAGES } from "@/lib/options";

function ExportButton({ q }: { q: string }) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  if (!can("acc", "export")) return null;
  return (
    <>
      <ErrorNote>{error}</ErrorNote>
      <Button variant="outline" disabled={busy} onClick={() => run(() => downloadFile(`/contacts/export?q=${encodeURIComponent(q)}`, "contacts.csv"))}>
        <Download className="size-4" /> {tr("Export CSV")}
      </Button>
    </>
  );
}

function Related({ row }: { row: Row }) {
  const { tr, can } = useAuth();
  const more = [
    ...(can("opp") ? [["opportunities", "Opportunities"]] : []),
    ...(can("act") ? [["tasks", "Tasks"], ["calls", "Calls"], ["meetings", "Meetings"], ["notes", "Notes"]] : []),
    ...(can("cns") ? [["privacy-requests", "Privacy requests"], ["holds", "Holds"]] : []),
  ];
  return (
    <p className="flex flex-wrap gap-4 text-sm khmer-safe">
      <Link className="text-primary underline" href={`/channels?filter=contact_id:${row.id}`}>{tr("Channels")}</Link>
      {more.map(([path, label]) => <Link key={path} className="text-primary underline" href={`/${path}?filter=contact_id:${row.id}`}>{tr(label)}</Link>)}
      <span>{tr("Activities")}: {row.activity_count}</span>
      <span>{tr("Merged records")}: {row.merged_ids?.length ?? 0}</span>
    </p>
  );
}

export default function ContactsPage() {
  return (
    <ResourcePage
      config={{
        path: "contacts", module: "acc", title: "Contacts", noun: "contact", icon: Contact,
        subtitle: "People at your accounts. Names are kept exactly as entered.",
        columns: [
          { key: "full_name", label: "Full name", sort: true },
          { key: "account_name", label: "Account" },
          { key: "preferred_language", label: "Preferred language", render: (r) => labelIn(LANGUAGES, r.preferred_language) },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [{ name: "preferred_language", label: "Preferred language", options: LANGUAGES }],
        fields: [
          { name: "full_name", label: "Full name" },
          { name: "account_id", label: "Account", type: "ref", from: { path: "/accounts", label: (r) => String(r.legal_name), nameKey: "account_name" } },
          { name: "preferred_language", label: "Preferred language", type: "select", options: LANGUAGES, initial: "km" },
        ],
        headerActions: (q) => <ExportButton q={q} />,
        detail: ({ row }) => <Related row={row} />,
      }}
    />
  );
}
