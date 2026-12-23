"use client";

import { Rows3 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ResourcePage } from "@/components/resource-page";
import { Badge } from "@/components/ui";

const CODES = [
  "OK", "MISSING_SOURCE_KEY", "MISSING_ACCOUNT_NAME", "MISSING_FULL_NAME", "MISSING_PROVINCE", "INVALID_LANGUAGE", "INVALID_EMAIL", "INVALID_PHONE",
  "COUNTRY_REQUIRED", "INELIGIBLE_OWNER", "DUPLICATE_IN_FILE", "DUPLICATE_SOURCE_KEY", "DUPLICATE_CHANNEL", "AMBIGUOUS_ACCOUNT", "TOO_MANY_COLUMNS", "VALUE_TOO_LONG",
];

export default function ImportRowsPage() {
  const { ts } = useAuth();
  return (
    <ResourcePage
      config={{
        path: "import-rows", module: "int", title: "Import rows", noun: "import row", icon: Rows3, defaultSort: "row_no",
        subtitle: "The result for each row. Row 1 is the first row under the header.",
        columns: [
          { key: "import_no", label: "Import no.", kind: "code" },
          { key: "row_no", label: "Row", kind: "number", sort: true },
          { key: "error_code", label: "Result", sort: true, render: (r) => <Badge tone={r.error_code === "OK" ? "emerald" : "rose"} dot>{ts(r.error_code)}</Badge> },
          { key: "raw_ref", label: "Source reference", kind: "code" },
        ],
        filters: [{ name: "error_code", label: "Result", options: CODES.map((c) => ({ value: c, label: c.replaceAll("_", " ") })) }],
      }}
    />
  );
}
