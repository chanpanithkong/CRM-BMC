"use client";

import React from "react";
import { RotateCw, Send } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ErrorNote, RecordLink, ResourcePage, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { post } from "@/lib/api";

function Delivery({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  if (row.delivered_at) return null;
  return (
    <div className="space-y-3 text-sm">
      {row.not_connected && <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-warning khmer-safe">{tr("This connector has no address or signing secret yet, so nothing is sent.")} <RecordLink href={`/connectors?open=${row.connector_id}`}>{tr("Open connector")}</RecordLink></p>}
      <ErrorNote>{error}</ErrorNote>
      {can("int", "manage") && !row.not_connected && <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => post(`/outbox/${row.id}/retry`, { row_version: row.row_version }).then(reload))}><RotateCw className="size-4" /> {tr("Send again now")}</Button>}
    </div>
  );
}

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
          { key: "confirmed_at", label: "Confirmed", kind: "datetime", detail: true },
          { key: "payload_ref", label: "Payload reference", kind: "code", detail: true },
          { key: "last_error", label: "Last error", detail: true },
        ],
        detail: (ctx) => <Delivery {...ctx} />,
      }}
    />
  );
}
