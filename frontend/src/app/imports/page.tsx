"use client";

import React, { useState } from "react";
import Link from "next/link";
import { CheckCheck, ClipboardList, Download, FileUp, Loader2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type ActionContext, ErrorNote, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Button, Input, Select } from "@/components/ui";
import { apiFetch, downloadFile, patch, post } from "@/lib/api";

// Load them in this order: each one points at the source keys of the one before.
const KINDS = [
  { value: "CONTACTS", label: "Contacts", columns: "source_key,account_name,full_name,preferred_language,email,phone,country,province,owner_email", money: false },
  { value: "DEALS", label: "Deals", columns: "source_key,contact_key,stage,amount,currency,close_date,status,closed_on,loss_reason,competitor,owner_email,notes", money: true },
  { value: "AGREEMENTS", label: "Agreements", columns: "source_key,deal_key,starts,ends,annual_amount,currency,status,notes", money: true },
  { value: "CONSENT", label: "Recorded consent", columns: "source_key,contact_key,medium,address,purpose,decision,effective,evidence_ref,country", money: false },
];
const TOTALS: Record<string, string> = { rows: "Accepted rows", USD: "Total USD", KHR: "Total KHR" };
const kindOf = (value: string) => KINDS.find((k) => k.value === value) ?? KINDS[0];

function TotalFields({ money, value, set }: { money: boolean; value: Record<string, string>; set: (v: Record<string, string>) => void }) {
  const { tr } = useAuth();
  return (
    <fieldset className="grid gap-3 sm:grid-cols-3">
      <legend className="mb-1.5 text-sm font-medium khmer-safe">{tr("Totals from the other system (optional)")}</legend>
      {Object.entries(TOTALS).filter(([k]) => money || k === "rows").map(([k, label]) => (
        <div key={k} className="grid gap-1">
          <label htmlFor={`total-${k}`} className="text-xs text-muted-foreground khmer-safe">{tr(label)}</label>
          <Input id={`total-${k}`} type="number" min={0} step={k === "rows" ? 1 : "any"} value={value[k] ?? ""} onChange={(e) => set({ ...value, [k]: e.target.value })} />
        </div>
      ))}
      <p className="text-xs text-muted-foreground khmer-safe sm:col-span-3">{tr("If the file does not add up to these, nothing is imported.")}</p>
    </fieldset>
  );
}

function filled(totals: Record<string, string>, money: boolean) {
  const given = Object.entries(totals).filter(([k, v]) => v !== "" && (money || k === "rows"));
  return given.length ? Object.fromEntries(given) : null;
}

function UploadForm({ done }: { done: (row: Row) => void }) {
  const { tr } = useAuth();
  const { busy, error, run } = useAction();
  const [file, setFile] = useState<File | null>(null);
  const [source, setSource] = useState("");
  const [kind, setKind] = useState(KINDS[0]);
  const [totals, setTotals] = useState<Record<string, string>>({});
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      const body = new FormData();
      body.append("file", file!);
      const stored = await apiFetch<{ file_key: string; digest: string }>("/files", { method: "POST", body });
      done(await post<Row>("/imports", { file_key: stored.file_key, digest: stored.digest, source, kind: kind.value, expected: filled(totals, kind.money) }));
    });
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      <ErrorNote>{error}</ErrorNote>
      <div className="grid gap-1.5">
        <label htmlFor="kind" className="text-sm font-medium khmer-safe">{tr("What the file holds")}</label>
        <Select id="kind" value={kind.value} onChange={(e) => setKind(kindOf(e.target.value))}>
          {KINDS.map((k) => <option key={k.value} value={k.value}>{tr(k.label)}</option>)}
        </Select>
        <p className="text-xs text-muted-foreground khmer-safe">{tr("Import contacts first, then deals, then agreements.")}</p>
      </div>
      <div className="grid gap-1.5">
        <label htmlFor="file" className="text-sm font-medium khmer-safe">{tr("CSV file (UTF-8, up to 10 MB)")}</label>
        <input id="file" type="file" accept=".csv,text/csv" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="text-sm" />
        <a className="text-xs text-primary underline khmer-safe" download={`import-${kind.value.toLowerCase()}.csv`} href={`data:text/csv;charset=utf-8,${encodeURIComponent(`${kind.columns}\n`)}`}>{tr("Download an empty template")}</a>
      </div>
      <div className="grid gap-1.5">
        <label htmlFor="source" className="text-sm font-medium khmer-safe">{tr("Source system")}</label>
        <Input id="source" required maxLength={255} value={source} onChange={(e) => setSource(e.target.value)} />
        <p className="text-xs text-muted-foreground khmer-safe">{tr("Use the same name every time you import from this system. It prevents duplicates.")}</p>
      </div>
      <TotalFields money={kind.money} value={totals} set={setTotals} />
      <Button type="submit" disabled={busy || !file || !source.trim()}>{busy ? <Loader2 className="size-4 animate-spin" /> : <FileUp className="size-4" />} {tr("Upload")}</Button>
    </form>
  );
}

function ImportSteps({ row, reload }: ActionContext) {
  const { tr, ts, can } = useAuth();
  const { busy, error, run } = useAction();
  const act = (action: string) => run(() => post(`/imports/${row.id}/${action}`, { row_version: row.row_version }).then(reload));
  const money = kindOf(row.kind).money;
  const [totals, setTotals] = useState<Record<string, string>>(row.expected ?? {});
  const differences = Object.entries((row.differences ?? {}) as Record<string, { expected: string; found: string }>);
  const rejected = (row.total_rows ?? 0) - (row.status === "COMMITTED" ? row.inserted_rows : (row.valid_rows ?? 0));
  return (
    <div className="space-y-3">
      {row.prior_batch && (
        <p className="rounded-lg bg-warning-soft px-3.5 py-2.5 text-sm text-warning khmer-safe">
          {tr("The same file was imported before:")} <Link className="font-medium underline" href={`/imports?open=${row.prior_batch.id}`}>{row.prior_batch.doc_no}</Link> ({ts(row.prior_batch.status)})
        </p>
      )}
      <ErrorNote>{error}</ErrorNote>
      {row.status !== "STAGED" && row.totals && (
        <p className="text-sm khmer-safe">{Object.entries(row.totals as Record<string, string>).map(([k, v]) => `${tr(TOTALS[k])}: ${Number(v).toLocaleString("en-US")}`).join(" · ")}</p>
      )}
      {differences.length > 0 && (
        <div className="space-y-3 rounded-lg border border-danger/20 bg-danger-soft/70 p-3.5">
          <ul className="text-sm text-danger khmer-safe">
            {differences.map(([k, d]) => <li key={k}>{tr("{name}: expected {expected}, found {found}", { name: tr(TOTALS[k]), expected: d.expected, found: d.found })}</li>)}
          </ul>
          {can("int", "manage") && row.status === "VALIDATED" && (
            <>
              <TotalFields money={money} value={totals} set={setTotals} />
              <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => patch(`/imports/${row.id}`, { row_version: row.row_version, expected: filled(totals, money) }).then(reload))}>{tr("Save the corrected totals")}</Button>
            </>
          )}
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {can("int", "manage") && row.status === "STAGED" && (
          <Button disabled={busy} onClick={() => act("validate")}><ClipboardList className="size-4" /> {tr("Check the file (no changes)")}</Button>
        )}
        {can("int", "manage") && row.status === "VALIDATED" && row.valid_rows > 0 && differences.length === 0 && (
          <Button disabled={busy} onClick={() => act("commit")}><CheckCheck className="size-4" /> {tr("Import {n} valid rows", { n: row.valid_rows })}</Button>
        )}
        {row.status !== "STAGED" && (
          <Link href={`/import-rows?filter=import_id:${row.id}`} className="inline-flex h-9 items-center rounded-lg border border-input px-3.5 text-sm font-medium hover:bg-accent khmer-safe">{tr("View rows")}</Link>
        )}
        {rejected > 0 && (
          <Button variant="outline" disabled={busy} onClick={() => run(() => downloadFile(`/imports/${row.id}/rejected`, "rejected.csv"))}><Download className="size-4" /> {tr("Download {n} rejected rows", { n: rejected })}</Button>
        )}
      </div>
    </div>
  );
}

export default function ImportsPage() {
  return (
    <ResourcePage
      config={{
        path: "imports", module: "int", title: "Imports", noun: "import", icon: FileUp,
        subtitle: "Load contacts, deals, agreements and consent from CSV files: upload, check, then import the valid rows once.",
        columns: [
          { key: "doc_no", label: "Import no.", kind: "code", sort: true },
          { key: "doc_date", label: "Date", kind: "date", sort: true },
          { key: "kind", label: "Kind", kind: "status" },
          { key: "source", label: "Source system" },
          { key: "status", label: "Status", kind: "status", sort: true },
          { key: "total_rows", label: "Rows", kind: "number" },
          { key: "valid_rows", label: "Valid", kind: "number" },
          { key: "inserted_rows", label: "Imported", kind: "number" },
          { key: "digest", label: "File checksum", kind: "code", detail: true },
          { key: "mapping", label: "Column mapping", kind: "json", detail: true },
          { key: "notes", label: "Notes", detail: true },
        ],
        filters: [{ name: "kind", label: "Kind", options: KINDS }, { name: "status", label: "Status", options: ["STAGED", "VALIDATED", "COMMITTED"].map((s) => ({ value: s, label: s })) }],
        createForm: (done) => <UploadForm done={done} />,
        canEdit: (r) => r.status === "STAGED",
        fields: [
          { name: "source", label: "Source system", only: "edit" },
          { name: "notes", label: "Notes", type: "textarea", optional: true, only: "edit" },
        ],
        detail: (ctx) => <ImportSteps {...ctx} />,
      }}
    />
  );
}
