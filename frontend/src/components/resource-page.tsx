"use client";

import React, { Suspense, useCallback, useEffect, useId, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { LucideIcon } from "lucide-react";
import { ArrowDown, ArrowUp, ArrowUpDown, Loader2, Pencil, Plus, Search, X } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { RefPicker } from "@/components/ref-picker";
import { apiFetch, apiFetchPage, errorText, formatDate, formatDateTime, isoToLocal, localToIso, patch, post, ApiError, type PageMeta } from "@/lib/api";
import { Badge, Button, Card, cn, Input, Modal, PageHeader, PaginationBar, Select, statusTone } from "@/components/ui";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Row = Record<string, any> & { id: string };
type Kind = "text" | "status" | "bool" | "datetime" | "date" | "code" | "number" | "json";

export interface Column {
  key: string;
  label: string;
  kind?: Kind;
  sort?: boolean;
  /** Detail view only. */
  detail?: boolean;
  render?: (row: Row) => React.ReactNode;
}

export interface Field {
  name: string;
  label: string;
  type?: "text" | "email" | "password" | "number" | "decimal" | "date" | "datetime" | "bool" | "textarea" | "select" | "ref";
  options?: { value: string; label: string }[];
  /** For type "ref": list endpoint, option label, and the row key holding the current name. */
  from?: { path: string; label: (r: Row) => string; nameKey: string };
  optional?: boolean;
  /** An optional field that can be emptied again on an existing record. */
  clearable?: boolean;
  only?: "create" | "edit";
  help?: string;
  /** Starting value of a new record; on an edit-only field it hides the current value. */
  initial?: string | boolean;
  /** For type "ref": the name shown for `initial`. */
  initialLabel?: string;
  /** Suggests values for other fields when this one is chosen. */
  autofill?: (value: string) => Promise<Record<string, { value: string; label?: string }> | null>;
}

export interface ActionContext {
  row: Row;
  reload: () => void;
}

export interface ResourceConfig {
  path: string;
  module: string;
  title: string;
  subtitle: string;
  icon: LucideIcon;
  /** Singular, for "New ..." and "Edit ..." headings. */
  noun: string;
  columns: Column[];
  fields?: Field[];
  search?: boolean;
  filters?: { name: string; label: string; options: { value: string; label: string }[] }[];
  history?: boolean;
  defaultSort?: string;
  canCreate?: (role: string) => boolean;
  canEdit?: (row: Row) => boolean;
  /** Extra content at the bottom of the detail view. */
  detail?: (ctx: ActionContext) => React.ReactNode;
  headerActions?: (query: string) => React.ReactNode;
  /** Shown above the list; `version` changes whenever a record does. */
  summary?: (version: number) => React.ReactNode;
  /** Replaces the generated create form. */
  createForm?: (done: (row: Row) => void) => React.ReactNode;
  /** Opens a new record right away, for records that need more work after saving. */
  openCreated?: boolean;
}

export function Value({ row, col }: { row: Row; col: Column }) {
  const { tr, ts } = useAuth();
  if (col.render) return <>{col.render(row)}</>;
  const v = row[col.key];
  if (v === null || v === undefined || v === "") return <span className="text-muted-foreground">—</span>;
  switch (col.kind) {
    case "status":
      return <Badge tone={statusTone(String(v))} dot>{ts(String(v))}</Badge>;
    case "bool":
      return <Badge tone={v ? "emerald" : "slate"} dot>{tr(v ? "Yes" : "No")}</Badge>;
    case "datetime":
      return <span className="whitespace-nowrap tabular-nums">{formatDateTime(v)}</span>;
    case "date":
      return <span className="whitespace-nowrap tabular-nums">{formatDate(v)}</span>;
    case "number":
      return <span className="tabular-nums">{Number(v).toLocaleString("en-US", { maximumFractionDigits: 8 })}</span>;
    case "code":
      return <span className="font-mono text-xs break-all">{String(v)}</span>;
    case "json":
      return <Changes value={v} />;
    default:
      return <span className="khmer-safe break-words">{String(v)}</span>;
  }
}

export function Changes({ value }: { value: Record<string, unknown> | null }) {
  if (!value || Object.keys(value).length === 0) return <span className="text-muted-foreground">—</span>;
  return (
    <ul className="space-y-0.5 text-xs">
      {Object.entries(value).map(([k, v]) => (
        <li key={k} className="break-all">
          <span className="text-muted-foreground">{k}:</span> {v === null ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v)}
        </li>
      ))}
    </ul>
  );
}

export function ErrorNote({ children }: { children?: React.ReactNode }) {
  return children ? (
    <div role="alert" className="rounded-lg border border-danger/20 bg-danger-soft/70 px-3.5 py-2.5 text-sm text-danger khmer-safe">{children}</div>
  ) : null;
}

/** Runs one request at a time and keeps its error, so buttons cannot be pressed twice. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = useCallback(async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await work();
      return true;
    } catch (e) {
      setError(errorText(e));
      return false;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run, setError };
}

export function ResourcePage({ config }: { config: ResourceConfig }) {
  return (
    <Suspense>
      <Screen config={config} />
    </Suspense>
  );
}

function Screen({ config }: { config: ResourceConfig }) {
  const { user, tr, can } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const q = params.get("q") ?? "";
  const filters = params.getAll("filter");
  const sort = params.get("sort") ?? "";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const pageSize = [10, 25, 50].includes(Number(params.get("page_size"))) ? Number(params.get("page_size")) : 25;
  const openId = params.get("open");
  const creating = params.get("create") === "1";

  // List state lives in the address, so back, reload and shared links all work.
  const go = useCallback(
    (change: Record<string, string | string[] | null>) => {
      const next = new URLSearchParams(window.location.search);
      for (const [k, v] of Object.entries(change)) {
        next.delete(k);
        for (const x of Array.isArray(v) ? v : v ? [v] : []) next.append(k, x);
      }
      router.replace(next.size ? `${pathname}?${next}` : pathname, { scroll: false });
    },
    [router, pathname]
  );

  const [rows, setRows] = useState<Row[] | null>(null);
  const [meta, setMeta] = useState<PageMeta>({ page: 1, page_size: pageSize, total: 0 });
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);

  const query = new URLSearchParams();
  if (q) query.set("q", q);
  filters.forEach((f) => query.append("filter", f));
  if (sort || config.defaultSort) query.set("sort", sort || config.defaultSort!);
  query.set("page", String(page));
  query.set("page_size", String(pageSize));
  const url = `/${config.path}?${query}`;

  const allowed = can(config.module);
  useEffect(() => {
    if (!allowed) return;
    let live = true; // a slow earlier answer must not replace a newer one
    apiFetchPage<Row>(url)
      .then((r) => live && (setRows(r.data), setMeta(r.meta), setError("")))
      .catch((e) => live && (setRows([]), setError(errorText(e))));
    return () => {
      live = false;
    };
  }, [url, tick, allowed]);

  const [text, setText] = useState(q);
  useEffect(() => setText(q), [q]);
  useEffect(() => {
    if (text === q) return;
    const timer = setTimeout(() => go({ q: text, page: null }), 300);
    return () => clearTimeout(timer);
  }, [text, q, go]);

  if (!allowed) return <Card className="p-8 text-center text-sm text-muted-foreground khmer-safe">{tr("Your role does not include this page.")}</Card>;

  const mayCreate = Boolean(config.fields || config.createForm) && can(config.module, "create") && (config.canCreate?.(user!.role) ?? true);
  const shown = config.columns.filter((c) => !c.detail);
  const known = new Set((config.filters ?? []).map((f) => f.name));
  const otherFilters = filters.filter((f) => !known.has(f.split(":")[0]));

  return (
    <div className="space-y-5">
      <PageHeader
        title={config.title}
        subtitle={config.subtitle}
        icon={config.icon}
        action={
          <>
            {config.headerActions?.(q)}
            {mayCreate && (
              <Button onClick={() => go({ create: "1" })}>
                <Plus className="size-4" /> {tr(`New ${config.noun}`)}
              </Button>
            )}
          </>
        }
      />
      {config.summary?.(tick)}
      <Card className="p-4">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          {config.search !== false && (
            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" />
              <Input className="pl-9" type="search" aria-label={tr("Search...")} placeholder="Search..." value={text} onChange={(e) => setText(e.target.value)} />
            </div>
          )}
          {config.filters?.map((f) => (
            <Select
              key={f.name}
              className="w-full sm:w-48"
              aria-label={tr(f.label)}
              value={filters.find((x) => x.startsWith(`${f.name}:`))?.slice(f.name.length + 1) ?? ""}
              onChange={(e) => go({ filter: [...filters.filter((x) => !x.startsWith(`${f.name}:`)), ...(e.target.value ? [`${f.name}:${e.target.value}`] : [])], page: null })}
            >
              <option value="">{`${tr(f.label)}: ${tr("All")}`}</option>
              {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </Select>
          ))}
          {otherFilters.map((f) => (
            <button key={f} type="button" onClick={() => go({ filter: filters.filter((x) => x !== f), page: null })} className="inline-flex cursor-pointer items-center gap-1 rounded-full border border-border bg-muted/50 px-2.5 py-1 text-xs khmer-safe">
              {tr("Linked records only")} <X className="size-3" />
            </button>
          ))}
        </div>
        <ErrorNote>{error}</ErrorNote>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-xs text-muted-foreground uppercase">
                {shown.map((c) => {
                  const dir = sort === c.key ? "asc" : sort === `-${c.key}` ? "desc" : null;
                  const Icon = dir === "asc" ? ArrowUp : dir === "desc" ? ArrowDown : ArrowUpDown;
                  return (
                    <th key={c.key} scope="col" aria-sort={dir ? (dir === "asc" ? "ascending" : "descending") : undefined} className="px-2 py-3 text-left font-medium khmer-safe">
                      {c.sort ? (
                        <button type="button" onClick={() => go({ sort: dir === "asc" ? `-${c.key}` : dir === "desc" ? null : c.key, page: null })} className={cn("inline-flex cursor-pointer items-center gap-1 uppercase hover:text-foreground", dir && "font-bold text-primary")}>
                          {tr(c.label)} <Icon className={cn("size-3", !dir && "opacity-45")} />
                        </button>
                      ) : tr(c.label)}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows?.map((row) => (
                <tr key={row.id} className="cursor-pointer hover:bg-muted/40" onClick={() => go({ open: row.id })}>
                  {shown.map((c, i) => (
                    <td key={c.key} className="max-w-72 px-2 py-2.5 align-top">
                      {i === 0 ? (
                        <button type="button" className="cursor-pointer text-left font-medium text-primary hover:underline" onClick={(e) => (e.stopPropagation(), go({ open: row.id }))}>
                          <Value row={row} col={c} />
                        </button>
                      ) : (
                        <Value row={row} col={c} />
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {rows === null && <p className="py-10 text-center text-sm text-muted-foreground khmer-safe">{tr("Loading data...")}</p>}
          {rows?.length === 0 && !error && <p className="py-10 text-center text-sm text-muted-foreground khmer-safe">{tr("No records found")}</p>}
        </div>
        <PaginationBar
          page={page}
          pageSize={pageSize}
          totalItems={meta.total}
          more={Boolean(meta.more)}
          totalPages={Math.max(1, Math.ceil(meta.total / pageSize))}
          onPageChange={(p) => go({ page: String(p) })}
          onPageSizeChange={(s) => go({ page_size: String(s), page: null })}
        />
      </Card>
      {openId && <Detail key={openId} id={openId} config={config} onClose={() => go({ open: null })} onChanged={reload} />}
      {creating && mayCreate && (
        <Modal open title={tr(`New ${config.noun}`)} onClose={() => go({ create: null })}>
          {config.createForm ? (
            config.createForm((row) => (reload(), go({ create: null, open: row.id })))
          ) : (
            <RecordForm config={config} onDone={(made) => (reload(), go({ create: null, open: config.openCreated ? (made as Row).id : null }))} onCancel={() => go({ create: null })} />
          )}
        </Modal>
      )}
    </div>
  );
}

interface HistoryEvent {
  id: string;
  action: string;
  actor_name: string;
  created_at: string;
  reason: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
}

function Detail({ id, config, onClose, onChanged }: { id: string; config: ResourceConfig; onClose: () => void; onChanged: () => void }) {
  const { tr, can } = useAuth();
  const [row, setRow] = useState<Row | null>(null);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [events, setEvents] = useState<HistoryEvent[] | null>(null);

  const load = useCallback(() => {
    setEvents(null);
    apiFetch<Row>(`/${config.path}/${id}`).then((r) => (setRow(r), setError(""))).catch((e) => setError(errorText(e)));
  }, [id, config.path]);
  useEffect(load, [load]);
  const changed = () => {
    load();
    onChanged();
  };

  const editable = row && config.fields?.some((f) => f.only !== "create") && can(config.module, "update") && (config.canEdit?.(row) ?? true);
  return (
    <Modal open title={tr(editing ? `Edit ${config.noun}` : config.title)} onClose={onClose} maxWidth="max-w-3xl">
      <ErrorNote>{error}</ErrorNote>
      {!row && !error && <p className="text-sm text-muted-foreground khmer-safe">{tr("Loading data...")}</p>}
      {row && editing && <RecordForm config={config} row={row} onDone={() => (setEditing(false), changed())} onCancel={() => (setEditing(false), load())} />}
      {row && !editing && (
        <div className="space-y-5">
          {row.redirected_from && <p className="rounded-lg bg-info-soft px-3.5 py-2.5 text-sm text-info khmer-safe">{tr("That contact was merged. You are viewing the surviving record.")}</p>}
          <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {config.columns.map((c) => (
              <div key={c.key} className="min-w-0">
                <dt className="text-xs text-muted-foreground khmer-safe">{tr(c.label)}</dt>
                <dd className="mt-0.5 text-sm"><Value row={row} col={c} /></dd>
              </div>
            ))}
          </dl>
          {config.detail?.({ row, reload: changed })}
          <div className="flex flex-wrap gap-2 border-t border-border pt-4">
            {editable && <Button onClick={() => setEditing(true)}><Pencil className="size-4" /> {tr("Edit")}</Button>}
            {config.history !== false && !events && (
              <Button variant="outline" onClick={() => apiFetch<HistoryEvent[]>(`/${config.path}/${row.id}/history`).then(setEvents).catch((e) => setError(errorText(e)))}>
                {tr("Change history")}
              </Button>
            )}
          </div>
          {events && (
            <ol className="space-y-3">
              {events.length === 0 && <li className="text-sm text-muted-foreground khmer-safe">{tr("No changes recorded")}</li>}
              {events.map((e) => (
                <li key={e.id} className="rounded-lg border border-border p-3 text-sm">
                  <p className="flex flex-wrap justify-between gap-2">
                    <span><b className="font-medium">{tr(e.action)}</b> · {e.actor_name}</span>
                    <span className="text-xs text-muted-foreground">{formatDateTime(e.created_at)}</span>
                  </p>
                  {e.reason && <p className="mt-1 text-muted-foreground khmer-safe">{e.reason}</p>}
                  {(e.before || e.after) && (
                    <div className="mt-2 grid gap-3 sm:grid-cols-2">
                      <div><p className="text-xs font-medium khmer-safe">{tr("Before")}</p><Changes value={e.before} /></div>
                      <div><p className="text-xs font-medium khmer-safe">{tr("After")}</p><Changes value={e.after} /></div>
                    </div>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </Modal>
  );
}

function RecordForm({ config, row, onDone, onCancel }: { config: ResourceConfig; row?: Row; onDone: (saved: unknown) => void; onCancel: () => void }) {
  const fields = config.fields!.filter((f) => !f.only || f.only === (row ? "edit" : "create"));
  const send = (body: Record<string, unknown>) => (row ? patch(`/${config.path}/${row.id}`, { ...body, row_version: row.row_version }) : post(`/${config.path}`, body));
  return <FieldsForm fields={fields} row={row} send={send} onDone={onDone} onCancel={onCancel} />;
}

/** Labelled inputs that send only what was filled in, or only what changed when a row is given. */
export function FieldsForm({ fields, row, send, onDone, onCancel, submitLabel = "Save", danger }: {
  fields: Field[];
  row?: Row;
  send: (body: Record<string, unknown>) => Promise<unknown>;
  onDone: (saved: unknown) => void;
  onCancel?: () => void;
  submitLabel?: string;
  danger?: boolean;
}) {
  const { tr } = useAuth();
  const form = useId();
  const start = (f: Field): string | boolean => {
    const v = row?.[f.name];
    if (f.type === "bool") return v ?? f.initial ?? false;
    if (v === null || v === undefined || f.type === "password" || (f.only === "edit" && f.initial !== undefined)) return f.initial ?? "";
    return f.type === "datetime" ? isoToLocal(v) : String(v);
  };
  const [initial] = useState(() => Object.fromEntries(fields.map((f) => [f.name, start(f)])));
  const [values, setValues] = useState(initial);
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [filled, setFilled] = useState<Record<string, { label?: string; n: number }>>({});
  const set = (name: string, v: string | boolean) => {
    setValues((o) => ({ ...o, [name]: v }));
    const autofill = fields.find((f) => f.name === name)?.autofill;
    if (!autofill || !v) return;
    autofill(v as string)
      .then((found) => {
        if (!found) return;
        setValues((o) => ({ ...o, ...Object.fromEntries(Object.entries(found).map(([k, x]) => [k, x.value])) }));
        setFilled((o) => ({ ...o, ...Object.fromEntries(Object.entries(found).map(([k, x]) => [k, { label: x.label, n: (o[k]?.n ?? 0) + 1 }])) }));
      })
      .catch(() => undefined); // only a suggestion
  };

  const submit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (busy) return;
    const missing = Object.fromEntries(fields.filter((f) => !f.optional && f.type !== "bool" && !values[f.name]).map((f) => [f.name, tr("This field is required")]));
    setProblems(missing);
    if (Object.keys(missing).length) return;
    const body: Record<string, unknown> = {};
    for (const f of fields) {
      const v = values[f.name];
      if (row ? v === initial[f.name] : v === "") continue;
      if (v === "" && f.optional && !(row && f.clearable) && f.name !== "notes") continue;
      body[f.name] = f.type === "number" ? Number(v) : f.type === "datetime" ? localToIso(v as string) : v === "" ? null : v;
    }
    setBusy(true);
    setError("");
    try {
      onDone(await send(body));
    } catch (err) {
      const own = err instanceof ApiError ? err.fields.filter((p) => fields.some((f) => f.name === p.field)) : [];
      setProblems(Object.fromEntries(own.map((p) => [p.field, tr(p.message_en)])));
      if (!own.length) setError(errorText(err));
      setBusy(false);
    }
  };

  return (
    <form
      noValidate
      onSubmit={submit}
      onKeyDown={(e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
          e.preventDefault();
          submit();
        }
      }}
      className="space-y-4"
    >
      <ErrorNote>{error}</ErrorNote>
      {fields.map((f, i) => {
        const id = `${form}-${f.name}`;
        const problem = problems[f.name];
        const common = { id, disabled: busy, autoFocus: Boolean(onCancel) && i === 0 && f.type !== "ref", "aria-invalid": !!problem, "aria-describedby": problem || f.help ? `${id}-note` : undefined };
        const v = values[f.name];
        return (
          <div key={f.name} className="grid gap-1.5">
            {f.type !== "bool" && (
              <label htmlFor={id} className="text-sm font-medium khmer-safe">
                {tr(f.label)} {!f.optional && <span aria-hidden className="text-danger">*</span>}
              </label>
            )}
            {f.type === "bool" ? (
              <label className="flex items-center gap-2 text-sm khmer-safe">
                <input type="checkbox" {...common} checked={v as boolean} onChange={(e) => set(f.name, e.target.checked)} className="size-4 accent-[var(--primary)]" /> {tr(f.label)}
              </label>
            ) : f.type === "select" ? (
              <Select id={id} disabled={busy} aria-label={tr(f.label)} value={v as string} onChange={(e) => set(f.name, e.target.value)}>
                <option value="">{tr("Select...")}</option>
                {f.options!.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </Select>
            ) : f.type === "ref" ? (
              <RefPicker key={filled[f.name]?.n ?? 0} id={id} disabled={busy} path={f.from!.path} labelOf={f.from!.label} value={v as string} initialLabel={filled[f.name]?.label ?? row?.[f.from!.nameKey] ?? f.initialLabel} onChange={(x) => set(f.name, x)} />
            ) : f.type === "textarea" ? (
              <textarea {...common} rows={3} value={v as string} onChange={(e) => set(f.name, e.target.value)} className="w-full rounded-lg border border-input bg-card px-3 py-2 text-sm khmer-safe focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/25 focus-visible:outline-none" />
            ) : (
              <Input
                {...common}
                type={f.type === "datetime" ? "datetime-local" : f.type === "decimal" ? "text" : (f.type ?? "text")}
                inputMode={f.type === "decimal" ? "decimal" : undefined}
                autoComplete={f.type === "password" ? "new-password" : "off"}
                value={v as string}
                onChange={(e) => set(f.name, e.target.value)}
              />
            )}
            {(problem || f.help) && <p id={`${id}-note`} className={cn("text-xs khmer-safe", problem ? "text-danger" : "text-muted-foreground")}>{problem || tr(f.help!)}</p>}
          </div>
        );
      })}
      <div className="flex justify-end gap-2 border-t border-border pt-4">
        {onCancel && <Button type="button" variant="outline" onClick={onCancel}>{tr("Cancel")}</Button>}
        <Button type="submit" variant={danger ? "danger" : undefined} disabled={busy} title={tr("Save (Ctrl+S)")}>{busy && <Loader2 className="size-4 animate-spin" />} {tr(submitLabel)}</Button>
      </div>
    </form>
  );
}

/** Action buttons of a record; each opens its own small form. */
export function ActionForms({ actions }: { actions: { label: string; submit: string; danger?: boolean; fields: Field[]; send: (body: Record<string, unknown>) => Promise<unknown>; onDone: () => void; note?: string }[] }) {
  const { tr } = useAuth();
  const [open, setOpen] = useState<string | null>(null);
  const current = actions.find((a) => a.label === open);
  if (current)
    return (
      <div className="space-y-3 rounded-lg border border-border p-4">
        <h4 className="text-sm font-semibold khmer-safe">{tr(current.label)}</h4>
        {current.note && <p className="text-sm text-muted-foreground khmer-safe">{tr(current.note)}</p>}
        <FieldsForm key={current.label} fields={current.fields} send={current.send} submitLabel={current.submit} danger={current.danger} onCancel={() => setOpen(null)} onDone={() => (setOpen(null), current.onDone())} />
      </div>
    );
  return (
    <div className="flex flex-wrap gap-2">
      {actions.map((a) => (
        <Button key={a.label} size="sm" variant={a.danger ? "outline" : undefined} onClick={() => setOpen(a.label)}>{tr(a.label)}</Button>
      ))}
    </div>
  );
}

export function RecordLink({ href, children }: { href: string; children: React.ReactNode }) {
  return <Link className="text-primary underline khmer-safe" href={href}>{children}</Link>;
}
