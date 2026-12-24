"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRightLeft, CalendarDays, CircleCheck, CirclePlus, CircleX, Handshake, History, LifeBuoy, type LucideIcon, Phone } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { apiFetch, formatDateTime, formatMoney } from "@/lib/api";
import { CALL_OUTCOMES, labelIn, PRIORITIES } from "@/lib/options";

interface Item {
  id: string;
  kind: string;
  at: string;
  ref: string | null;
  title: string | null;
  detail: string | null;
  seconds: number | null;
  amount: string | null;
  currency: string | null;
  contact_name: string | null;
  by_name: string | null;
  href: string;
}

const KINDS: Record<string, [LucideIcon, string]> = {
  CALL: [Phone, "Call logged"],
  MEETING: [CalendarDays, "Meeting"],
  CASE_OPENED: [LifeBuoy, "Case opened"],
  CASE_RESOLVED: [CircleCheck, "Case resolved"],
  DEAL_CREATED: [CirclePlus, "Deal created"],
  DEAL_STAGE: [ArrowRightLeft, "Deal moved to a new stage"],
  DEAL_WON: [Handshake, "Deal won"],
  DEAL_LOST: [CircleX, "Deal lost"],
};

/** SRS 6.1. Everyone sees the parts their role may see. */
export function Timeline({ accountId }: { accountId: string }) {
  const { tr } = useAuth();
  const { busy, error, run } = useAction();
  const [items, setItems] = useState<Item[] | null>(null);
  const [next, setNext] = useState<string | null>(null);

  const load = useCallback(
    (cursor: string | null) =>
      run(async () => {
        const page = await apiFetch<{ items: Item[]; next: string | null }>(`/accounts/${accountId}/timeline?limit=10${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`);
        setItems((old) => (cursor && old ? [...old, ...page.items] : page.items));
        setNext(page.next);
      }),
    [accountId, run],
  );
  useEffect(() => {
    load(null);
  }, [load]);

  const facts = (i: Item) =>
    [
      i.ref,
      i.title,
      i.kind === "CALL" ? tr(labelIn(CALL_OUTCOMES, i.detail ?? "")) : i.detail && tr(labelIn(PRIORITIES, i.detail)),
      i.seconds ? tr("{n} min", { n: Math.max(1, Math.round(i.seconds / 60)) }) : null,
      i.amount && i.currency ? formatMoney(i.amount, i.currency) : null,
      i.contact_name,
      i.by_name,
    ].filter(Boolean);

  return (
    <section aria-label={tr("Timeline")} className="space-y-3">
      <h4 className="flex items-center gap-2 text-sm font-semibold khmer-safe"><History className="size-4" /> {tr("Timeline")}</h4>
      <ErrorNote>{error}</ErrorNote>
      {items?.length === 0 && <p className="text-sm text-muted-foreground khmer-safe">{tr("Nothing has happened with this account yet")}</p>}
      {items && items.length > 0 && (
        <ol className="divide-y divide-border rounded-lg border border-border text-sm">
          {items.map((i) => {
            const [Icon, label] = KINDS[i.kind] ?? [History, i.kind];
            return (
              <li key={`${i.kind}-${i.id}`} className="flex gap-3 p-3">
                <Icon className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
                <div className="min-w-0">
                  <p className="flex flex-wrap items-baseline gap-x-2 khmer-safe">
                    <Link href={i.href} className="font-medium text-primary underline">{tr(label)}</Link>
                    <time dateTime={i.at} className="text-xs text-muted-foreground">{formatDateTime(i.at)}</time>
                  </p>
                  <p className="break-words text-muted-foreground khmer-safe">{facts(i).join(" · ")}</p>
                </div>
              </li>
            );
          })}
        </ol>
      )}
      {next && <Button size="sm" variant="outline" disabled={busy} onClick={() => load(next)}>{tr("Show older")}</Button>}
    </section>
  );
}
