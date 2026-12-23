"use client";

import React, { useState } from "react";
import { Eye } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, useAction } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { post } from "@/lib/api";

/** Shows a masked address on request; the server logs every use. */
export function Reveal({ path, module }: { path: string; module: string }) {
  const { tr, can } = useAuth();
  const { busy, error, run } = useAction();
  const [clear, setClear] = useState<{ address: string; original_input: string } | null>(null);
  if (!can(module, "update")) return null;
  return (
    <div className="space-y-2">
      <ErrorNote>{error}</ErrorNote>
      {clear ? (
        <p className="text-sm khmer-safe">
          <b className="font-mono">{clear.address}</b>
          {clear.original_input !== clear.address && <span className="text-muted-foreground"> · {tr("Entered as")} {clear.original_input}</span>}
        </p>
      ) : (
        <Button variant="outline" size="sm" disabled={busy} onClick={() => run(async () => setClear(await post(`${path}/reveal`)))}>
          <Eye className="size-4" /> {tr("Show address (this is logged)")}
        </Button>
      )}
    </div>
  );
}
