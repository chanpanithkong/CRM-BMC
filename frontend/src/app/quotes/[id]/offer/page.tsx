"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Printer } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ErrorNote } from "@/components/resource-page";
import { Button } from "@/components/ui";
import { apiFetch, errorText, formatDate, formatMoney } from "@/lib/api";
import { translate } from "@/lib/i18n";

interface Offer {
  doc_no: string; doc_date: string; expires: string; revision: number; status: string; currency_code: string; discount_pct: string; tax_label: string; tax_pct: string;
  subtotal: string; net: string; tax: string; total: string; khr: string | null; exchange_rate: string; seller_name: string; seller_city: string;
  account_name: string; account_address: string; contact_name: string; language: string; remarks: string[];
  lines: { line_no: number; label: string; quantity: number; unit_price: string; amount: string }[];
}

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

  // Both languages on every label: the reader of a signed offer may not be the contact.
  const both = (text: string) => (offer.language === "km" ? `${translate(text, "km")} / ${text}` : `${text} / ${translate(text, "km")}`);
  const money = (v: string | number) => formatMoney(v, offer.currency_code);
  return (
    <div className="min-h-screen bg-neutral-200 py-8 print:bg-white print:py-0">
      <style>{"@page { size: A4; margin: 16mm 14mm; } @media print { html, body { background: #fff !important; } nextjs-portal { display: none; } }"}</style>
      <div className="mx-auto mb-4 flex max-w-[210mm] justify-end px-4 print:hidden">
        <Button onClick={() => window.print()}><Printer className="size-4" /> {tr("Print or save as PDF")}</Button>
      </div>
      <article className="mx-auto max-w-[210mm] bg-white p-6 text-[13px] leading-relaxed text-black shadow sm:p-[14mm] print:max-w-none print:p-0 print:shadow-none khmer-safe">
        <header className="flex flex-wrap justify-between gap-6 border-b-2 border-black pb-4">
          <div><p className="text-xl font-bold">{offer.seller_name}</p><p>{offer.seller_city}</p></div>
          <div className="text-right"><h1 className="text-xl font-bold">{both("Quotation")}</h1><p className="font-mono">{offer.doc_no}</p></div>
        </header>
        <section className="grid gap-6 py-5 sm:grid-cols-2 print:grid-cols-2">
          <div>
            <p className="text-neutral-600">{both("Prepared for")}</p>
            <p className="font-semibold">{offer.account_name}</p><p>{offer.contact_name}</p><p>{offer.account_address}</p>
          </div>
          <dl className="grid h-fit grid-cols-[auto_auto] gap-x-4 sm:justify-end print:justify-end">
            <dt className="text-neutral-600">{both("Date")}</dt><dd>{formatDate(offer.doc_date)}</dd>
            <dt className="text-neutral-600">{both("Valid until")}</dt><dd className="font-semibold">{formatDate(offer.expires)}</dd>
          </dl>
        </section>
        <table className="w-full border-collapse">
          <thead className="table-header-group">
            <tr className="border-y border-black text-left align-bottom">
              <th className="py-1.5 pr-2">#</th><th className="w-full px-2">{both("Description")}</th><th className="px-2 text-right">{both("Quantity")}</th>
              <th className="px-2 text-right">{both("Unit price")}</th><th className="pl-2 text-right">{both("Amount")}</th>
            </tr>
          </thead>
          <tbody>
            {offer.lines.map((x, i) => (
              <tr key={x.line_no} className="break-inside-avoid border-b border-neutral-300 align-top">
                <td className="py-1.5 pr-2">{i + 1}</td><td className="px-2">{x.label}</td><td className="px-2 text-right tabular-nums">{x.quantity}</td>
                <td className="px-2 text-right whitespace-nowrap tabular-nums">{money(x.unit_price)}</td><td className="pl-2 text-right whitespace-nowrap tabular-nums">{money(x.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="break-inside-avoid">
          <dl className="mt-3 ml-auto grid w-fit grid-cols-[auto_auto] gap-x-8 gap-y-0.5 text-right">
            <dt>{both("Subtotal")}</dt><dd className="tabular-nums">{money(offer.subtotal)}</dd>
            {Number(offer.discount_pct) > 0 && <><dt>{both("Discount")} {Number(offer.discount_pct)}%</dt><dd className="tabular-nums">{money(Number(offer.net) - Number(offer.subtotal))}</dd></>}
            <dt>{both("Net")}</dt><dd className="tabular-nums">{money(offer.net)}</dd>
            <dt>{offer.tax_label} {Number(offer.tax_pct)}%</dt><dd className="tabular-nums">{money(offer.tax)}</dd>
            <dt className="border-t border-black pt-1 text-base font-bold">{both("Total")}</dt><dd className="border-t border-black pt-1 text-base font-bold tabular-nums">{money(offer.total)}</dd>
            {offer.khr && <><dt className="text-neutral-600">{both("In riel")} (1 USD = {Number(offer.exchange_rate).toLocaleString("en-US")})</dt><dd className="text-neutral-600 tabular-nums">{formatMoney(offer.khr, "KHR")}</dd></>}
          </dl>
          {offer.remarks.length > 0 && <div className="mt-6"><p className="font-semibold">{both("Remarks")}</p><ul className="list-disc pl-5">{offer.remarks.map((r, i) => <li key={i}>{r}</li>)}</ul></div>}
          <div className="mt-14 grid grid-cols-2 gap-12">
            {[offer.seller_name, offer.account_name].map((name) => <div key={name} className="border-t border-black pt-1"><p className="font-semibold">{name}</p><p className="text-neutral-600">{both("Name, signature and date")}</p></div>)}
          </div>
        </div>
      </article>
    </div>
  );
}
