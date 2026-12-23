import type { Field, Row } from "@/components/resource-page";
import { apiFetch } from "@/lib/api";

/** Choosing a stage suggests its usual probability. */
export const STAGE_FIELD: Field = {
  name: "stage_id",
  label: "Stage",
  type: "ref",
  from: { path: "/stages", label: (r) => `${r.label} · ${r.default_pct}%`, nameKey: "stage_label" },
  autofill: async (id) => ({ probability: { value: String((await apiFetch<Row>(`/stages/${id}`)).default_pct) } }),
};
