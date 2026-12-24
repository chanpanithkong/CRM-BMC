"use client";

import React from "react";
import { Camera, Download } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ReportResult } from "@/components/report-result";
import { type ActionContext, ErrorNote, ResourcePage, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { downloadFile } from "@/lib/api";
import { labelIn, METRICS } from "@/lib/options";

function SnapshotWork({ row }: ActionContext) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  return (
    <div className="space-y-4">
      <ReportResult result={row.totals} />
      <ErrorNote>{error}</ErrorNote>
      {can("rpt", "export") && (
        <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => downloadFile(`/snapshots/${row.id}/export`, "snapshot.csv"))}><Download className="size-4" /> {tr("Download as a spreadsheet file")}</Button>
      )}
    </div>
  );
}

export default function SnapshotsPage() {
  const { tr } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "snapshots", module: "rpt", title: "Snapshots", noun: "snapshot", icon: Camera, history: false, search: false,
        subtitle: "Figures as they were at one moment. Later changes do not touch them.",
        columns: [
          { key: "report_title", label: "Report" },
          { key: "metric", label: "Measure", render: (r) => tr(labelIn(METRICS, r.metric)) },
          { key: "as_of", label: "Calculated at", kind: "datetime", sort: true },
          { key: "created_by_name", label: "Made by" },
        ],
        detail: (ctx) => <SnapshotWork {...ctx} />,
      }}
    />
  );
}
