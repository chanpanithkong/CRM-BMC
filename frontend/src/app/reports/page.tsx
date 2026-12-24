"use client";

import React, { useEffect, useState } from "react";
import { Camera, ChartColumn } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ReportResult, type Result } from "@/components/report-result";
import { type ActionContext, ErrorNote, type Field, FieldsForm, RecordLink, ResourcePage, type Row, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { errorText, formatDate, patch, post } from "@/lib/api";
import { labelIn, METRICS, PERIODS } from "@/lib/options";

const FIELDS: Field[] = [
  { name: "title", label: "Title" },
  { name: "metric", label: "Measure", type: "select", options: METRICS },
  { name: "period", label: "Period", type: "select", options: PERIODS, initial: "THIS_MONTH" },
  { name: "date_from", label: "From", type: "date", optional: true, clearable: true, help: "Only with chosen dates." },
  { name: "date_to", label: "To", type: "date", optional: true, clearable: true },
  { name: "owner_id", label: "Seller", type: "ref", optional: true, clearable: true, help: "Leave empty for the whole branch.", from: { path: "/reports/sellers", label: (r) => String(r.full_name), nameKey: "owner_name" } },
];

/** The form is flat; the API keeps period, dates and seller together as filters. */
function ReportForm({ row, done, cancel }: { row?: Row; done: (saved: Row) => void; cancel?: () => void }) {
  const flat = row && { ...row, period: undefined, ...row.filters };
  const send = (body: Record<string, unknown>) => {
    const { title, metric, period, date_from, date_to, owner_id } = { ...flat, ...body } as Record<string, string | null | undefined>;
    const filters = { period, ...(period === "CUSTOM" ? { date_from: date_from || null, date_to: date_to || null } : {}), ...(owner_id ? { owner_id } : {}) };
    return row ? patch(`/reports/${row.id}`, { title, metric, filters, row_version: row.row_version }) : post("/reports", { title, metric, filters });
  };
  return <FieldsForm fields={FIELDS} row={flat as Row | undefined} send={send} onDone={(saved) => done(saved as Row)} onCancel={cancel} />;
}

function ReportWork({ row, reload }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [editing, setEditing] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [problem, setProblem] = useState("");
  const [saved, setSaved] = useState<string | null>(null);
  useEffect(() => {
    post<{ result: Result }>(`/reports/${row.id}/run`, {}).then((r) => (setResult(r.result), setProblem(""))).catch((e) => setProblem(errorText(e)));
  }, [row]);
  if (editing) return <ReportForm row={row} cancel={() => setEditing(false)} done={() => (setEditing(false), reload())} />;
  return (
    <div className="space-y-4 text-sm">
      <ErrorNote>{problem || error}</ErrorNote>
      {result ? <ReportResult result={result} reportId={row.id} /> : !problem && <p className="text-muted-foreground khmer-safe">{tr("Loading data...")}</p>}
      {can("rpt", "update") && (
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => setEditing(true)}>{tr("Edit report")}</Button>
          <Button size="sm" disabled={busy} onClick={() => run(async () => setSaved((await post<{ snapshot_id: string }>(`/reports/${row.id}/snapshot`, {})).snapshot_id))}><Camera className="size-4" /> {tr("Keep a snapshot")}</Button>
          {saved && <RecordLink href={`/snapshots?open=${saved}`}>{tr("Open the snapshot")}</RecordLink>}
        </div>
      )}
    </div>
  );
}

export default function ReportsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "reports", module: "rpt", title: "Reports", noun: "report", icon: ChartColumn, openCreated: true,
        subtitle: "Saved measures. Everyone sees figures only for what their role covers in the current branch.",
        columns: [
          { key: "title", label: "Title", sort: true },
          { key: "metric", label: "Measure", sort: true, render: (r) => tr(labelIn(METRICS, r.metric)) },
          { key: "period", label: "Period", render: (r) => (r.filters.period === "CUSTOM" ? `${formatDate(r.filters.date_from)} – ${formatDate(r.filters.date_to)}` : tr(labelIn(PERIODS, r.filters.period))) },
          { key: "owner_name", label: "Seller" },
        ],
        filters: [{ name: "metric", label: "Measure", options: METRICS }],
        createForm: (done) => <ReportForm done={done} />,
        detail: (ctx) => <ReportWork {...ctx} />,
      }}
    />
  );
}
