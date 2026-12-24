"use client";

import React, { useEffect, useState } from "react";
import { CircleCheck, Printer } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type Offer, OfferSheet } from "@/components/offer-sheet";
import { ErrorNote, useAction } from "@/components/resource-page";
import { Button, Card, Input } from "@/components/ui";
import { errorText, formatDateTime, post } from "@/lib/api";

interface Shown extends Offer {
  can_accept: boolean;
  accepted_by: string | null;
  accepted_at: string | null;
}

/** Opened by the customer from their own link, without an account. The token stays in the part of the address that is never sent to a server log. */
export default function QuoteOfferPage() {
  const { tr, lang, setLang } = useAuth();
  const { busy, error, run } = useAction();
  const [token, setToken] = useState("");
  const [offer, setOffer] = useState<Shown | null>(null);
  const [problem, setProblem] = useState("");
  const [signer, setSigner] = useState("");
  const [agreed, setAgreed] = useState(false);
  useEffect(() => {
    const open = () => {
      const given = window.location.hash.slice(1);
      setToken(given);
      setOffer(null);
      setProblem("");
      post<Shown>("/quote-offers/view", { token: given }).then(setOffer).catch((e) => setProblem(errorText(e)));
    };
    open();
    window.addEventListener("hashchange", open);
    return () => window.removeEventListener("hashchange", open);
  }, []);
  const accept = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => setOffer(await post<Shown>("/quote-offers/accept", { token, signer, agreed })));
  };
  return (
    <main className="min-h-screen bg-neutral-200 py-6 print:bg-white print:py-0">
      <style>{"@page { size: A4; margin: 16mm 14mm; } @media print { html, body { background: #fff !important; } }"}</style>
      <div className="mx-auto mb-4 flex max-w-[210mm] justify-end gap-2 px-4 print:hidden">
        <Button variant="outline" onClick={() => setLang(lang === "km" ? "en" : "km")}>{lang === "km" ? "English" : "ខ្មែរ"}</Button>
        {offer && <Button variant="outline" onClick={() => window.print()}><Printer className="size-4" /> {tr("Print or save as PDF")}</Button>}
      </div>
      {problem && <Card className="mx-auto max-w-md p-8"><ErrorNote>{problem}</ErrorNote></Card>}
      {!offer && !problem && <p className="p-8 text-center text-sm text-black khmer-safe">{tr("Loading data...")}</p>}
      {offer && (
        <>
          <OfferSheet offer={offer} />
          <Card className="mx-auto mt-4 max-w-[210mm] space-y-4 p-6 print:hidden">
            {offer.accepted_at ? (
              <p role="status" className="flex items-center gap-2 text-sm text-success khmer-safe"><CircleCheck className="size-5 shrink-0" /> {tr("Accepted by {name} on {when}. Thank you.", { name: offer.accepted_by ?? "", when: formatDateTime(offer.accepted_at) })}</p>
            ) : offer.can_accept ? (
              <form onSubmit={accept} className="space-y-4">
                <h2 className="font-semibold khmer-safe">{tr("Accept this quotation")}</h2>
                <label className="grid max-w-sm gap-1.5 text-sm khmer-safe">{tr("Your full name")}<Input autoComplete="name" maxLength={255} value={signer} onChange={(e) => setSigner(e.target.value)} required /></label>
                <label className="flex items-start gap-2 text-sm khmer-safe"><input type="checkbox" className="mt-1" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} required /> {tr("I accept this quotation for {account}, and I am allowed to do so.", { account: offer.account_name })}</label>
                <p className="text-xs text-muted-foreground khmer-safe">{tr("Your name, the time and your internet address are recorded.")}</p>
                <ErrorNote>{error}</ErrorNote>
                <Button type="submit" disabled={busy || !agreed}>{tr("Accept quotation")}</Button>
              </form>
            ) : (
              <p className="text-sm khmer-safe">{tr("This quotation can no longer be accepted online. Please ask your contact.")}</p>
            )}
          </Card>
        </>
      )}
    </main>
  );
}
