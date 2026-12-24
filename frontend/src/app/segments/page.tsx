"use client";

import React, { useEffect, useState } from "react";
import { Filter, Plus, X } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RefPicker } from "@/components/ref-picker";
import { type ActionContext, ErrorNote, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Button, Input, Select } from "@/components/ui";
import { apiFetch, errorText, patch, post } from "@/lib/api";
import { DEAL_STATUSES, labelIn, LANGUAGES, MEDIA, SEGMENT_FIELDS } from "@/lib/options";

interface Rule {
  field: string;
  op: "eq" | "ne" | "in";
  value: string | string[];
}
const COMPARE = [
  { value: "eq", label: "is" },
  { value: "ne", label: "is not" },
  { value: "in", label: "is one of" },
];
const CHOICES: Record<string, { value: string; label: string }[]> = { preferred_language: LANGUAGES, medium: MEDIA, deal_status: DEAL_STATUSES };
const listed = (v: Rule["value"]) => (Array.isArray(v) ? v.join(", ") : v);

/** Every rule must hold; none means everyone who agreed. */
function SegmentForm({ row, done, cancel }: { row?: Row; done: (saved: Row) => void; cancel?: () => void }) {
  const { tr } = useAuth();
  const { busy, error, run } = useAction();
  const [label, setLabel] = useState<string>(row?.label ?? "");
  const [rules, setRules] = useState<(Rule & { key: number })[]>(() => ((row?.filter_json.rules ?? []) as Rule[]).map((r, key) => ({ ...r, value: listed(r.value), key })));
  const change = (key: number, part: Partial<Rule>) => setRules((all) => all.map((r) => (r.key === key ? { ...r, ...part } : r)));
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const filter_json = {
      rules: rules.map(({ field, op, value }) => ({ field, op, value: op === "in" ? listed(value).split(",").map((x) => x.trim()).filter(Boolean) : listed(value) })),
    };
    run(async () => done(row ? await patch<Row>(`/segments/${row.id}`, { label, filter_json, row_version: row.row_version }) : await post<Row>("/segments", { label, filter_json })));
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      <ErrorNote>{error}</ErrorNote>
      <label className="grid gap-1.5 text-sm font-medium khmer-safe">
        {tr("Name")}
        <Input value={label} onChange={(e) => setLabel(e.target.value)} required maxLength={255} />
      </label>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium khmer-safe">{tr("Rules")}</legend>
        <p className="text-xs text-muted-foreground khmer-safe">{tr("People must match every rule. Without rules, everyone who agreed to promotions is included.")}</p>
        {rules.map((r) => (
          <div key={r.key} className="grid gap-2 sm:grid-cols-[1fr_9rem_1.4fr_auto]">
            <Select aria-label={tr("Field")} value={r.field} onChange={(e) => change(r.key, { field: e.target.value, value: "", ...(e.target.value === "account_id" && r.op === "in" ? { op: "eq" as const } : {}) })}>
              {SEGMENT_FIELDS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </Select>
            <Select aria-label={tr("Comparison")} value={r.op} onChange={(e) => change(r.key, { op: e.target.value as Rule["op"] })}>
              {COMPARE.filter((o) => o.value !== "in" || r.field === "province" || r.op === "in").map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </Select>
            {r.field === "account_id" && r.op !== "in" ? (
              <AccountPicker value={listed(r.value)} onChange={(value) => change(r.key, { value })} />
            ) : CHOICES[r.field] && r.op !== "in" ? (
              <Select aria-label={tr("Value")} value={listed(r.value)} onChange={(e) => change(r.key, { value: e.target.value })}>
                <option value="">{tr("Select...")}</option>
                {CHOICES[r.field].map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </Select>
            ) : (
              <Input aria-label={tr("Value")} required placeholder={r.op === "in" ? "Separate with commas" : ""} value={listed(r.value)} onChange={(e) => change(r.key, { value: e.target.value })} />
            )}
            <Button type="button" variant="outline" size="sm" aria-label={tr("Remove rule")} onClick={() => setRules((all) => all.filter((x) => x.key !== r.key))}><X className="size-4" /></Button>
          </div>
        ))}
        {rules.length < 10 && (
          <Button type="button" variant="outline" size="sm" onClick={() => setRules((all) => [...all, { key: Date.now(), field: "province", op: "eq", value: "" }])}><Plus className="size-4" /> {tr("Add rule")}</Button>
        )}
      </fieldset>
      <div className="flex justify-end gap-2 border-t border-border pt-4">
        {cancel && <Button type="button" variant="outline" onClick={cancel}>{tr("Cancel")}</Button>}
        <Button type="submit" disabled={busy || !label.trim() || rules.some((r) => !listed(r.value).trim())}>{tr("Save")}</Button>
      </div>
    </form>
  );
}

function AccountPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const name = useAccountName(value);
  if (value && name === null) return <Input disabled aria-label="..." value="..." readOnly />;
  return <RefPicker path="/accounts" labelOf={(r) => String(r.legal_name)} value={value} initialLabel={name ?? ""} onChange={onChange} />;
}

function useAccountName(id: string) {
  const [name, setName] = useState<string | null>(null);
  useEffect(() => {
    if (id) apiFetch<Row>(`/accounts/${id}`).then((r) => setName(r.legal_name)).catch(() => setName(id));
  }, [id]);
  return name;
}

function RuleText({ rule }: { rule: Rule }) {
  const { tr } = useAuth();
  const account = useAccountName(rule.field === "account_id" && !Array.isArray(rule.value) ? rule.value : "");
  const values = (Array.isArray(rule.value) ? rule.value : [rule.value]).map((v) => account ?? (CHOICES[rule.field] ? tr(labelIn(CHOICES[rule.field], v)) : v));
  return <li className="khmer-safe">{tr(labelIn(SEGMENT_FIELDS, rule.field))} {tr(labelIn(COMPARE, rule.op))} <b className="font-medium">{values.join(", ")}</b></li>;
}

interface Preview {
  matched: number;
  duplicates: number;
  without_permission: number;
  recipients: number;
  sample: { contact_name: string; medium: string; address: string }[];
}

function SegmentWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const [editing, setEditing] = useState(false);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    apiFetch<Preview>(`/segments/${row.id}/preview`).then(setPreview).catch((e) => setError(errorText(e)));
  }, [row]);
  if (editing) return <SegmentForm row={row} cancel={() => setEditing(false)} done={() => (setEditing(false), reload())} />;
  const rules = row.filter_json.rules as Rule[];
  return (
    <div className="space-y-4 text-sm">
      {rules.length ? <ul className="list-disc space-y-1 pl-5">{rules.map((r, i) => <RuleText key={i} rule={r} />)}</ul> : <p className="khmer-safe">{tr("Everyone who agreed to promotions")}</p>}
      <ErrorNote>{error}</ErrorNote>
      {preview && (
        <div className="space-y-2 rounded-lg border border-border p-4">
          <p className="khmer-safe"><b className="text-lg tabular-nums">{preview.recipients}</b> {tr("people would be written to now")}</p>
          <p className="text-muted-foreground khmer-safe">{tr("Matching addresses")}: {preview.matched} · {tr("Repeated addresses")}: {preview.duplicates} · {tr("Without permission")}: {preview.without_permission}</p>
          <ul className="space-y-0.5 text-xs">
            {preview.sample.map((s, i) => <li key={i} className="khmer-safe">{s.contact_name} · <span className="font-mono">{s.address}</span></li>)}
          </ul>
        </div>
      )}
      {can("mkt", "update") && <Button size="sm" onClick={() => setEditing(true)}>{tr("Edit segment")}</Button>}
    </div>
  );
}

export default function SegmentsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "segments", module: "mkt", title: "Segments", noun: "segment", icon: Filter, openCreated: true,
        subtitle: "Groups of people for campaigns. Who agreed to promotions is always checked on top.",
        columns: [
          { key: "label", label: "Name", sort: true },
          { key: "filter_json", label: "Rules", render: (r) => (r.filter_json.rules.length ? r.filter_json.rules.map((x: Rule) => tr(labelIn(SEGMENT_FIELDS, x.field))).join(", ") : tr("Everyone who agreed to promotions")) },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        createForm: (done) => <SegmentForm done={done} />,
        detail: (ctx) => <SegmentWork {...ctx} />,
      }}
    />
  );
}
