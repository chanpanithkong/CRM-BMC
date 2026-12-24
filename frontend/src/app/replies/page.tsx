"use client";

import React from "react";
import { MessagesSquare } from "lucide-react";
import { RecordLink, ResourcePage } from "@/components/resource-page";
import { REPLY_VISIBILITIES } from "@/lib/options";

export default function RepliesPage() {
  return (
    <ResourcePage
      config={{
        path: "replies", module: "sup", title: "Replies", noun: "reply", icon: MessagesSquare,
        subtitle: "Public answers go to the customer. Private notes never do.",
        columns: [
          { key: "message", label: "Message" },
          { key: "case_no", label: "Case", render: (r) => <RecordLink href={`/cases?open=${r.case_id}`}>{r.case_no}</RecordLink> },
          { key: "visibility", label: "Visibility", kind: "status" },
          { key: "author_name", label: "Author" },
          { key: "created_at", label: "Written at", kind: "datetime", sort: true },
        ],
        filters: [
          { name: "visibility", label: "Visibility", options: REPLY_VISIBILITIES },
        ],
        history: false,
        search: false,
      }}
    />
  );
}
