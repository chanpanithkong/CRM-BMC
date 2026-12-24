"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Printer } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { type Offer, OfferSheet } from "@/components/offer-sheet";
import { ErrorNote } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { apiFetch, errorText } from "@/lib/api";

/** The customer's copy on A4. Printing from the browser also saves it as PDF, with Khmer text and repeated table headings. */
export default function OfferPage() {
  const { id } = useParams<{ id: string }>();
  const { tr } = useAuth();
  const [offer, setOffer] = useState<Offer | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    apiFetch<Offer>(`/quotes/${id}/offer`).then(setOffer).catch((e) => setError(errorText(e)));
  }, [id]);
  useEffect(() => {
    if (offer) document.title = offer.doc_no;
  }, [offer]);
  if (error) return <div className="mx-auto max-w-xl p-8"><ErrorNote>{error}</ErrorNote></div>;
  if (!offer) return <p className="p-8 text-center text-sm khmer-safe">{tr("Loading data...")}</p>;

  return (
    <div className="min-h-screen bg-neutral-200 py-8 print:bg-white print:py-0">
      <style>{"@page { size: A4; margin: 16mm 14mm; } @media print { html, body { background: #fff !important; } nextjs-portal { display: none; } }"}</style>
      <div className="mx-auto mb-4 flex max-w-[210mm] justify-end px-4 print:hidden">
        <Button onClick={() => window.print()}><Printer className="size-4" /> {tr("Print or save as PDF")}</Button>
      </div>
      <OfferSheet offer={offer} />
    </div>
  );
}
