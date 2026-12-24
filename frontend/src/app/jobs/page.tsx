"use client";

import React, { useEffect, useState } from "react";
import { Cog } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, type Row } from "@/components/resource-page";
import { Badge, Card, PageHeader, statusTone } from "@/components/ui";
import { apiFetch, errorText, formatDate, formatDateTime } from "@/lib/api";
import { JOB_NAMES, labelIn } from "@/lib/options";

export default function JobsPage() {
  const { tr, ts } = useAuth();
  const [data, setData] = useState<{ failing: Row[]; runs: Row[] } | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    apiFetch<{ failing: Row[]; runs: Row[] }>("/jobs").then(setData).catch((e) => setError(errorText(e)));
  }, []);
  const name = (row: Row) => tr(labelIn(JOB_NAMES, row.job_name));
  return (
    <div className="space-y-5">
      <PageHeader title="Background work" subtitle="What the system does by itself, and what is failing now." icon={Cog} />
      <ErrorNote>{error}</ErrorNote>
      {data && (
        <>
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold khmer-safe">{tr("Failing now")}</h2>
            {data.failing.length === 0 && <p className="text-sm text-muted-foreground khmer-safe">{tr("Nothing is failing.")}</p>}
            <ul className="divide-y divide-border text-sm">
              {data.failing.map((f) => (
                <li key={f.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2 khmer-safe">
                  <b>{name(f)}</b> <Badge tone="rose">{tr("{n} failures", { n: f.failures })}</Badge> <code className="text-xs">{f.last_error}</code>
                  <span className="text-muted-foreground">{tr("Next attempt")}: {formatDateTime(f.next_attempt_at)}</span>
                </li>
              ))}
            </ul>
          </Card>
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold khmer-safe">{tr("Daily work of the last 7 days")}</h2>
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={tr("Daily work of the last 7 days")}>
              <table className="w-full text-sm">
                <thead><tr className="border-b border-border text-left text-xs text-muted-foreground khmer-safe"><th className="py-2 pr-3 font-medium">{tr("Date")}</th><th className="px-3 font-medium">{tr("Work")}</th><th className="px-3 font-medium">{tr("Status")}</th><th className="px-3 font-medium">{tr("Result")}</th></tr></thead>
                <tbody className="divide-y divide-border">
                  {data.runs.map((r) => <tr key={r.id}><td className="py-2 pr-3 whitespace-nowrap">{formatDate(r.run_on)}</td><td className="px-3 khmer-safe">{name(r)}</td><td className="px-3"><Badge tone={statusTone(r.status)} dot>{ts(r.status)}</Badge></td><td className="px-3">{r.summary}</td></tr>)}
                </tbody>
              </table>
            </div>
            {data.runs.length === 0 && <p className="py-4 text-center text-sm text-muted-foreground khmer-safe">{tr("Nothing has run yet.")}</p>}
          </Card>
        </>
      )}
    </div>
  );
}
