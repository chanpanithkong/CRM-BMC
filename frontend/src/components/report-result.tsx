"use client";

import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, type Row } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { apiFetchPage, errorText, formatDate, formatDateTime, formatMoney } from "@/lib/api";
import { labelIn, METRICS } from "@/lib/options";

interface Figure {
  group?: string | null;
  currency: string | null;
  value: string | null;
  numerator: string;
  denominator: string;
  records: number;
}
export interface Result {
  metric: string;
  kind: "PERCENT" | "COUNT" | "AMOUNT" | "AVERAGE";
  dated_by: string;
  date_from: string | null;
  date_to: string | null;
  as_of: string;
  branch: string;
  own_work_only: boolean;
  khr_per_usd: string | null;
  groups: Figure[];
  totals: Figure[];
}

function amount(r: Result, f: Figure) {
  if (f.value === null) return "—";
  if (r.kind === "AMOUNT" && f.currency) return formatMoney(f.value, f.currency);
  const n = Number(f.value).toLocaleString("en-US", { maximumFractionDigits: 2 });
  return r.kind === "PERCENT" ? `${n}%` : r.metric === "CASE_RESPONSE" ? `${n} min` : n;
}

/** The figures of a report or a snapshot. With `reportId`, each group opens the records behind it. */
export function ReportResult({ result, reportId }: { result: Result; reportId?: string }) {
  const { tr, ts } = useAuth();
  const [open, setOpen] = useState<Figure | null>(null);
  const name = (g?: string | null) => (g === null || g === undefined ? "—" : /^[A-Z_]+$/.test(g) ? ts(g) : g);
  const top = (currency: string | null) => Math.max(...result.groups.filter((g) => g.currency === currency).map((g) => Number(g.value ?? 0)), 0) || 1;
  return (
    <div className="space-y-4 text-sm">
      <div className="flex flex-wrap gap-3">
        {result.totals.map((t) => (
          <div key={t.currency ?? "-"} className="min-w-40 rounded-lg border border-border p-3">
            <p className="text-xs text-muted-foreground khmer-safe">{tr(labelIn(METRICS, result.metric))}</p>
            <p className="text-xl font-semibold tabular-nums">{amount(result, t)}</p>
            <p className="text-xs text-muted-foreground khmer-safe">{tr("Records")}: {t.records}</p>
          </div>
        ))}
        {result.totals.length === 0 && <p className="text-muted-foreground khmer-safe">{tr("Nothing to count in this period")}</p>}
      </div>
      {result.groups.length > 0 && (
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={tr("Report")}>
          <table className="w-full">
            <thead>
              <tr className="border-b border-border text-left text-xs text-muted-foreground">
                <th scope="col" className="px-2 py-2 font-medium khmer-safe">{tr("Group")}</th>
                <th scope="col" className="px-2 py-2 text-right font-medium khmer-safe">{tr("Value")}</th>
                <th scope="col" className="w-1/3 px-2 py-2"><span className="sr-only">{tr("Compared")}</span></th>
                <th scope="col" className="px-2 py-2 text-right font-medium khmer-safe">{tr("Records")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {result.groups.map((g) => (
                <tr key={`${g.currency}-${g.group}`}>
                  <td className="px-2 py-2 khmer-safe">
                    {reportId && g.group ? <button type="button" className="cursor-pointer text-left text-primary underline" onClick={() => setOpen(g)}>{name(g.group)}</button> : name(g.group)}
                  </td>
                  <td className="px-2 py-2 text-right whitespace-nowrap tabular-nums">{amount(result, g)}</td>
                  <td className="px-2 py-2"><div aria-hidden className="h-2 rounded-r bg-primary" style={{ width: `${Math.max(0, (Number(g.value ?? 0) / top(g.currency)) * 100)}%` }} /></td>
                  <td className="px-2 py-2 text-right tabular-nums">{g.records}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && reportId && <Records key={`${open.currency}-${open.group}`} reportId={reportId} figure={open} title={name(open.group)} onClose={() => setOpen(null)} />}
      <p className="text-xs text-muted-foreground khmer-safe">
        {tr("Branch")}: {result.branch}
        {result.own_work_only && <> · {tr("Your own work only")}</>} · {tr("Counted by")}: {tr(result.dated_by)}
        {result.date_from && result.metric !== "RENEWAL_EXPOSURE" && <> · {formatDate(result.date_from)} – {formatDate(result.date_to)}</>} · {tr("Calculated at")} {formatDateTime(result.as_of)}
        {result.kind === "AMOUNT" && result.khr_per_usd && <> · USD 1 = KHR {Number(result.khr_per_usd).toLocaleString("en-US")}</>}
      </p>
    </div>
  );
}

function Records({ reportId, figure, title, onClose }: { reportId: string; figure: Figure; title: string; onClose: () => void }) {
  const { tr, ts } = useAuth();
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ rows: Row[]; total: number } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const query = new URLSearchParams({ page: String(page), page_size: "10", group: figure.group ?? "" });
    if (figure.currency) query.set("currency", figure.currency);
    apiFetchPage<Row>(`/reports/${reportId}/rows?${query}`).then((r) => setData({ rows: r.data, total: r.meta.total })).catch((e) => setError(errorText(e)));
  }, [reportId, figure, page]);
  const when = (v: string | null) => (!v ? "—" : v.length === 10 ? formatDate(v) : formatDateTime(v.includes("T") ? v : null));
  return (
    <section className="space-y-2 rounded-lg border border-border p-4">
      <div className="flex items-center justify-between gap-2">
        <h4 className="font-semibold khmer-safe">{tr("Records behind")}: {title}</h4>
        <Button size="sm" variant="outline" onClick={onClose}>{tr("Close")}</Button>
      </div>
      <ErrorNote>{error}</ErrorNote>
      <ul className="divide-y divide-border">
        {data?.rows.map((r, i) => (
          <li key={i} className="flex flex-wrap justify-between gap-2 py-1.5">
            <span className="font-mono text-xs">{r.ref ?? "—"}</span>
            <span className="text-xs text-muted-foreground khmer-safe">{r.state ? ts(r.state) : ""} · {when(r.happened)}{r.amount !== null && r.currency && <> · {formatMoney(r.amount, r.currency)}</>}</span>
          </li>
        ))}
      </ul>
      {data && data.total > 10 && (
        <div className="flex gap-2">
          <Button size="sm" variant="outline" disabled={page === 1} onClick={() => setPage(page - 1)}>{tr("Previous")}</Button>
          <Button size="sm" variant="outline" disabled={page * 10 >= data.total} onClick={() => setPage(page + 1)}>{tr("Next")}</Button>
        </div>
      )}
    </section>
  );
}
