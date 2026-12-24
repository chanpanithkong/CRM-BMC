"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Headset } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, useAction } from "@/components/resource-page";
import { Button, Card } from "@/components/ui";

/** SEC-33: where a platform operator's one-time link leads. The token stays behind the #, so no server log holds it. */
export default function OperatorPage() {
  const { tr, openSupport } = useAuth();
  const { busy, error, run } = useAction();
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  useEffect(() => {
    // The address is cleaned at once, so the link does not stay in the browser's history.
    setToken((old) => old ?? window.location.hash.slice(1));
    window.history.replaceState(null, "", window.location.pathname);
  }, []);
  if (token === null) return null;
  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md space-y-4 p-8 text-center">
        <Headset className="mx-auto size-8 text-primary" />
        <h1 className="text-lg font-semibold khmer-safe">{tr("Support access")}</h1>
        {token ? (
          <>
            <p className="text-sm text-muted-foreground khmer-safe">{tr("The customer sees everything you open here. The link works once.")}</p>
            <ErrorNote>{error}</ErrorNote>
            <Button disabled={busy} onClick={() => run(async () => { await openSupport(token); router.replace("/"); })}>{tr("Enter the workspace")}</Button>
          </>
        ) : (
          <p className="text-sm khmer-safe">{tr("This link is not valid")}</p>
        )}
      </Card>
    </main>
  );
}
