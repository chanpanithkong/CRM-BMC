"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Gauge } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote } from "@/components/resource-page";
import { apiFetch, errorText } from "@/lib/api";
import { Card, PageHeader, StatCard } from "@/components/ui";

interface Figure {
  label: string;
  href: string;
  value: number; more?: boolean;
}

export default function DashboardPage() {
  const { user, t, tr, can, roleName } = useAuth();
  const [figures, setFigures] = useState<Figure[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (user?.must_change_password) return;
    apiFetch<Figure[]>("/dashboard/summary").then(setFigures).catch((e) => setError(errorText(e)));
  }, [user?.must_change_password]);

  return (
    <div className="space-y-5">
      <PageHeader title={t.nav.dashboard} subtitle={`${user?.full_name} · ${roleName}`} icon={Gauge} />
      <ErrorNote>{error}</ErrorNote>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {figures?.map((f) => (
          <Link key={f.href + f.label} href={f.href} className="rounded-xl focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
            <StatCard label={f.label} value={f.value.toLocaleString("en-US") + (f.more ? "+" : "")} icon={<ArrowUpRight className="size-4" />} />
          </Link>
        ))}
      </div>
      {figures?.length === 0 && <Card className="p-8 text-center text-sm text-muted-foreground khmer-safe">{can("rpt") ? <Link href="/reports" className="text-primary underline">{tr("Open the reports to see your figures")}</Link> : tr("Nothing to show for your role yet")}</Card>}
    </div>
  );
}
