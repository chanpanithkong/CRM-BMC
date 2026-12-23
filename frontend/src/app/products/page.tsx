"use client";

import React from "react";
import { Package } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";
import { formatMoney } from "@/lib/api";
import { CURRENCIES } from "@/lib/options";

export default function ProductsPage() {
  return (
    <ResourcePage
      config={{
        path: "products", module: "qte", title: "Products", noun: "product", icon: Package,
        subtitle: "The price list. Quotes keep the price they were written with.",
        columns: [
          { key: "sku", label: "SKU", kind: "code", sort: true },
          { key: "label", label: "Label", sort: true },
          { key: "unit_price", label: "Unit price", sort: true, render: (r) => <span className="whitespace-nowrap tabular-nums">{formatMoney(r.unit_price, r.currency)}</span> },
          { key: "updated_at", label: "Updated", kind: "datetime", sort: true },
        ],
        filters: [{ name: "currency", label: "Currency", options: CURRENCIES }],
        fields: [
          { name: "sku", label: "SKU" },
          { name: "label", label: "Label" },
          { name: "unit_price", label: "Unit price", type: "decimal", help: "Only a sales manager can change this later." },
          { name: "currency", label: "Currency", type: "select", options: CURRENCIES, initial: "USD" },
        ],
      }}
    />
  );
}
