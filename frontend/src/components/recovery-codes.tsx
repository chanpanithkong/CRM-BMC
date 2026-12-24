"use client";

import React from "react";
import { Copy, Download } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui";

/** Shown once: the server keeps no readable copy. */
export function RecoveryCodes({ codes }: { codes: string[] }) {
  const { tr } = useAuth();
  const save = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([codes.join("\n") + "\n"], { type: "text/plain" }));
    a.download = "crm-recovery-codes.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  };
  return (
    <div className="space-y-3 text-sm">
      <p className="khmer-safe">{tr("Keep these recovery codes somewhere safe. Each one replaces your authenticator once, for example when your phone is lost. They are not shown again.")}</p>
      <ul className="grid grid-cols-1 gap-1 rounded-lg bg-muted p-3 font-mono text-xs select-all sm:grid-cols-2">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
      <div className="flex flex-wrap gap-2">
        <Button type="button" size="sm" variant="outline" onClick={() => navigator.clipboard?.writeText(codes.join("\n"))}><Copy className="size-4" /> {tr("Copy")}</Button>
        <Button type="button" size="sm" variant="outline" onClick={save}><Download className="size-4" /> {tr("Save as file")}</Button>
      </div>
    </div>
  );
}
