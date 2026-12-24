"use client";

import React from "react";
import { Star } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { labelIn, RATINGS } from "@/lib/options";

export default function SurveysPage() {
  return (
    <ResourcePage
      config={{
        path: "surveys", module: "ren", title: "Surveys", noun: "survey", icon: Star,
        subtitle: "How satisfied customers are, from 1 to 5.",
        columns: [
          { key: "rating", label: "Rating", sort: true, render: (r) => <span aria-label={`${r.rating} / 5`}>{labelIn(RATINGS, String(r.rating))}</span> },
          { key: "agreement_no", label: "Agreement", render: (r) => <RecordLink href={`/agreements?open=${r.agreement_id}`}>{r.agreement_no}</RecordLink> },
          { key: "comment", label: "Comment" },
          { key: "created_at", label: "Recorded at", kind: "datetime", sort: true },
        ],
        filters: [
          { name: "rating", label: "Rating", options: RATINGS },
        ],
        fields: [
          { name: "agreement_id", label: "Agreement", type: "ref", only: "create", from: { path: "/agreements", label: (r) => `${r.doc_no} · ${r.account_name}`, nameKey: "agreement_no" } },
          { name: "rating", label: "Rating", type: "select", options: RATINGS },
          { name: "comment", label: "Comment" },
        ],
      }}
    />
  );
}
