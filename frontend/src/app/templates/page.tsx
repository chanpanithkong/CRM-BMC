"use client";

import React from "react";
import { LayoutTemplate } from "lucide-react";
import { Badge } from "@/components/ui";
import { labelIn, LANGUAGES } from "@/lib/options";
import { ResourcePage } from "@/components/resource-page";

export default function TemplatesPage() {
  return (
    <ResourcePage
      config={{
        path: "templates", module: "mkt", title: "Templates", noun: "template", icon: LayoutTemplate,
        subtitle: "Message texts. A template with a placeholder that cannot be filled in cannot be scheduled.",
        columns: [
          { key: "subject", label: "Subject", sort: true },
          { key: "locale", label: "Language", sort: true, render: (r) => labelIn(LANGUAGES, r.locale) },
          { key: "ready", label: "Ready to send", render: (r) => (r.ready ? <Badge tone="emerald" dot>Yes</Badge> : <Badge tone="rose" dot>No</Badge>) },
          { key: "body", label: "Text" },
          { key: "unresolved", label: "Placeholders that cannot be filled in", detail: true, render: (r) => (r.unresolved.length ? r.unresolved.join(", ") : "—") },
        ],
        filters: [
          { name: "locale", label: "Language", options: LANGUAGES },
        ],
        fields: [
          { name: "locale", label: "Language", type: "select", options: LANGUAGES, initial: "en" },
          { name: "subject", label: "Subject" },
          { name: "body", label: "Text", type: "textarea", help: "Up to 255 characters. Use {{full_name}}, {{account_name}} or {{sender_name}}. Your organization and a link to stop messages are added at the end." },
        ],
      }}
    />
  );
}
