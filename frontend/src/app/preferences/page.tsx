"use client";

import React from "react";
import { ToggleRight } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ActionForms, type Field, ResourcePage, type Row } from "@/components/resource-page";
import { formatDateTime, post } from "@/lib/api";
import { DECISIONS, labelIn, MEDIA, PURPOSES } from "@/lib/options";

const PROOF_FIELDS: Field[] = [
  { name: "evidence_ref", label: "Evidence reference", help: "Where the permission can be checked, such as a form number." },
  { name: "captured", label: "Captured at", type: "datetime", help: "Phnom Penh time" },
];

function PreferenceWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const act = (name: string) => (body: Record<string, unknown>) => post(`/preferences/${row.id}/${name}`, { ...body, row_version: row.row_version });
  const erased = row.erasure === "REDACTED";
  const unproven = !row.may_send && row.decision === "GRANTED" && row.purpose !== "SERVICE" && !erased;
  const actions = [
    ...(can("cns", "create") && !erased ? [{ label: "Add proof", submit: "Add proof", fields: PROOF_FIELDS, send: (body: Record<string, unknown>) => post("/proofs", { ...body, preference_id: row.id }), onDone: reload }] : []),
    ...(can("cns", "update") && row.decision !== "WITHDRAWN" && !erased
      ? [{ label: "Withdraw", submit: "Withdraw", danger: true, send: act("withdraw"), onDone: reload, note: "Stops everything with this purpose to this address, including messages already queued.", fields: [{ name: "origin", label: "How it was received" }, { name: "received", label: "Received at", type: "datetime", optional: true, help: "Leave empty for now." }] as Field[] }]
      : []),
    ...(can("cns", "manage") && !erased
      ? [{ label: "Erase address", submit: "Erase address", danger: true, send: act("redact"), onDone: reload, note: "Permanent. Needs a verified erasure request from another data steward. A legal hold defers it.", fields: [{ name: "reason", label: "Reason" }] as Field[] }]
      : []),
  ];
  return (
    <div className="space-y-4 text-sm">
      {unproven && <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-warning khmer-safe">{tr("Nothing is sent yet: the permission needs a proof, a verified address and a start date that has passed.")}</p>}
      {row.erasure === "DEFERRED" && <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-warning khmer-safe">{tr("Erasure is waiting for a legal hold.")}</p>}
      {row.proofs.length > 0 && <div><h4 className="font-semibold khmer-safe">{tr("Proofs")}</h4><ul>{row.proofs.map((p: Row) => <li key={p.id} className="khmer-safe">{p.evidence_ref} · {formatDateTime(p.captured)}</li>)}</ul></div>}
      {row.withdrawals.length > 0 && <div><h4 className="font-semibold khmer-safe">{tr("Withdrawals")}</h4><ul>{row.withdrawals.map((w: Row) => <li key={w.id} className="khmer-safe">{w.origin} · {formatDateTime(w.received)}</li>)}</ul></div>}
      {actions.length > 0 && <ActionForms actions={actions} />}
    </div>
  );
}

export default function PreferencesPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "preferences", module: "cns", title: "Preferences", noun: "preference", icon: ToggleRight,
        subtitle: "What each address may be used for. Without a recorded permission and its proof, no promotion is sent.",
        columns: [
          { key: "contact_name", label: "Contact" },
          { key: "medium", label: "Medium", render: (r) => tr(labelIn(MEDIA, r.medium)) },
          { key: "address", label: "Address", kind: "code" },
          { key: "purpose", label: "Purpose", sort: true, render: (r) => tr(labelIn(PURPOSES, r.purpose)) },
          { key: "decision", label: "Decision", kind: "status", sort: true },
          { key: "may_send", label: "May send now", kind: "bool" },
          { key: "effective", label: "Effective", kind: "datetime", sort: true },
          { key: "erasure", label: "Erasure", kind: "status", detail: true },
        ],
        filters: [
          { name: "purpose", label: "Purpose", options: PURPOSES },
          { name: "decision", label: "Decision", options: [...DECISIONS, { value: "WITHDRAWN", label: "Withdrawn" }] },
        ],
        fields: [
          { name: "channel_id", label: "Channel", type: "ref", only: "create", from: { path: "/channels", label: (r) => `${r.contact_name} · ${r.address}`, nameKey: "address" } },
          { name: "purpose", label: "Purpose", type: "select", options: PURPOSES, only: "create", help: "Each purpose and address needs its own permission." },
          { name: "decision", label: "Decision", type: "select", options: DECISIONS },
          { name: "effective", label: "Effective", type: "datetime", help: "Phnom Penh time" },
        ],
        canEdit: (r) => r.erasure !== "REDACTED",
        detail: (ctx) => <PreferenceWork {...ctx} />,
      }}
    />
  );
}
