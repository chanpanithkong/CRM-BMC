"use client";

import React, { useState } from "react";
import { KeyRound, Plug } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ErrorNote, ResourcePage, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { post } from "@/lib/api";
import { CONNECTOR_PURPOSES, labelIn } from "@/lib/options";

function Exchange({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [secret, setSecret] = useState("");
  if (!can("int", "manage")) return null;
  const renew = () => run(async () => (setSecret((await post<{ signing_secret: string }>(`/connectors/${row.id}/new-secret`, { row_version: row.row_version })).signing_secret), reload()));
  return (
    <section className="space-y-3 rounded-lg border border-border p-4 text-sm">
      <h4 className="font-semibold khmer-safe">{tr("Signed exchange")}</h4>
      {row.purpose === "BILLING" && !(row.endpoint_url && row.has_signing_secret) && <p className="text-warning khmer-safe">{tr("Won deals wait in the outbox until this connector has an address and a signing secret.")}</p>}
      {row.purpose !== "OTHER" && <p className="khmer-safe">{tr("The provider reports to this address:")} <code className="block font-mono text-xs break-all select-all">{row.incoming_url}</code></p>}
      <p className="text-muted-foreground khmer-safe">{tr("Both sides sign with this secret. A new one replaces the earlier one at once.")}</p>
      <ErrorNote>{error}</ErrorNote>
      {secret && <p role="status" className="khmer-safe">{tr("Copy it now. It is not shown again.")} <code className="block rounded bg-muted p-2 font-mono text-xs break-all select-all">{secret}</code></p>}
      <Button size="sm" variant="outline" disabled={busy} onClick={renew}><KeyRound className="size-4" /> {tr(row.has_signing_secret ? "Replace signing secret" : "Make signing secret")}</Button>
    </section>
  );
}

export default function ConnectorsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "connectors", module: "int", title: "Connectors", noun: "connector", icon: Plug,
        subtitle: "Outside systems this workspace exchanges events with.",
        columns: [
          { key: "provider", label: "Provider", sort: true },
          { key: "purpose", label: "Used for", render: (r) => tr(labelIn(CONNECTOR_PURPOSES, r.purpose)) },
          { key: "endpoint_url", label: "Address", kind: "code" },
          { key: "has_signing_secret", label: "Signing secret", kind: "bool" },
          { key: "source_label", label: "Lead source", detail: true },
          { key: "secret_ref", label: "Secret reference", kind: "code", detail: true },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        fields: [
          { name: "provider", label: "Provider" },
          { name: "purpose", label: "Used for", type: "select", options: CONNECTOR_PURPOSES, initial: "OTHER" },
          { name: "endpoint_url", label: "Address", optional: true, clearable: true, help: "Where won deals are sent, for example https://billing.example.com/events. Leave empty to hold them back." },
          { name: "source_id", label: "Lead source", type: "ref", optional: true, help: "Needed for a website form.", from: { path: "/sources?filter=active:true", label: (r) => r.label, nameKey: "source_label" } },
          { name: "secret_ref", label: "Secret reference", type: "password", only: "create", help: "Where the credential is kept, such as a vault path. It is never shown again." },
          { name: "secret_ref", label: "New secret reference", type: "password", only: "edit", optional: true, help: "Leave empty to keep the current one." },
        ],
        detail: (ctx) => <Exchange key={ctx.row.id} {...ctx} />,
      }}
    />
  );
}
