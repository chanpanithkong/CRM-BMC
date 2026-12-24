"use client";

import React, { useEffect, useState } from "react";
import { BellOff } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote, useAction } from "@/components/resource-page";
import { Button, Card } from "@/components/ui";
import { post } from "@/lib/api";

/** Opened from the link in a promotion, without signing in. Only the button changes anything: mail scanners open links too. */
export default function UnsubscribePage() {
  const { tr, lang, setLang } = useAuth();
  const { busy, error, run } = useAction();
  const [token, setToken] = useState<string | null>(null);
  const [done, setDone] = useState<{ sender: string; address: string | null } | null>(null);
  useEffect(() => {
    const read = () => setToken(window.location.hash.slice(1));
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  if (token === null) return null;
  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md space-y-4 p-8 text-center">
        <BellOff className="mx-auto size-8 text-primary" />
        <h1 className="text-lg font-semibold khmer-safe">{tr("Stop promotional messages")}</h1>
        {done ? (
          <p role="status" className="text-sm khmer-safe">{tr("Done. {sender} will send no more promotions to {address}.", { sender: done.sender, address: done.address ?? "—" })}</p>
        ) : token ? (
          <>
            <p className="text-sm text-muted-foreground khmer-safe">{tr("You will still get answers to your own requests.")}</p>
            <ErrorNote>{error}</ErrorNote>
            <Button disabled={busy} onClick={() => run(async () => setDone(await post("/unsubscribe", { token })))}>{tr("Stop these messages")}</Button>
          </>
        ) : (
          <p className="text-sm khmer-safe">{tr("This link is not valid")}</p>
        )}
        <button type="button" className="mx-auto block cursor-pointer text-xs text-muted-foreground underline" onClick={() => setLang(lang === "km" ? "en" : "km")}>{lang === "km" ? "English" : "ខ្មែរ"}</button>
      </Card>
    </main>
  );
}
