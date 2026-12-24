"use client";

import React, { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { apiFetch } from "@/lib/api";
import { cn, Input } from "@/components/ui";

type Row = Record<string, unknown> & { id: string };

/** Search-as-you-type choice of one record from a list endpoint. */
export function RefPicker({
  path, labelOf, value, initialLabel, onChange, id, disabled,
}: {
  path: string;
  labelOf: (r: Row) => string;
  value: string;
  initialLabel?: string;
  onChange: (id: string) => void;
  id?: string;
  disabled?: boolean;
}) {
  const { tr } = useAuth();
  const [label, setLabel] = useState(initialLabel ?? "");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [rows, setRows] = useState<Row[] | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    let live = true;
    const timer = setTimeout(() => {
      apiFetch<Row[]>(`${path}${path.includes("?") ? "&" : "?"}page_size=20&q=${encodeURIComponent(query)}`)
        .then((r) => live && (setRows(r), setActive(0)))
        .catch(() => live && setRows([]));
    }, 200);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [open, query, path]);

  const choose = (r: Row) => {
    setLabel(labelOf(r));
    setOpen(false);
    setQuery("");
    onChange(r.id);
  };
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.max(0, Math.min((rows?.length ?? 1) - 1, a + (e.key === "ArrowDown" ? 1 : -1))));
    } else if (e.key === "Enter" && open && rows?.[active]) {
      e.preventDefault();
      choose(rows[active]);
    } else if (e.key === "Escape" && open) {
      e.nativeEvent.stopImmediatePropagation();
      setOpen(false);
    }
  };

  return (
    <div ref={box} className="relative" onBlur={(e) => !box.current?.contains(e.relatedTarget as Node) && setOpen(false)}>
      <Input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-autocomplete="list"
        autoComplete="off"
        disabled={disabled}
        placeholder="Type to search..."
        value={open ? query : value ? label : ""}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setQuery(e.target.value);
          setOpen(true);
        }}
        onKeyDown={onKeyDown}
        className="pr-8"
      />
      {value && !disabled && (
        <button type="button" aria-label={tr("Clear")} onClick={() => onChange("")} className="absolute top-1.5 right-1.5 grid size-6 cursor-pointer place-items-center text-muted-foreground hover:text-foreground">
          <X className="size-4" />
        </button>
      )}
      {open && (
        <ul role="listbox" className="absolute z-20 mt-1 max-h-56 w-full overflow-y-auto rounded-xl border border-border bg-popover p-1.5 shadow-xl">
          {rows === null && <li className="px-2.5 py-2 text-xs text-muted-foreground">{tr("Loading data...")}</li>}
          {rows?.length === 0 && <li className="px-2.5 py-2 text-xs text-muted-foreground">{tr("No records found")}</li>}
          {rows?.map((r, i) => (
            <li key={r.id} role="option" aria-selected={i === active}>
              <button
                type="button"
                tabIndex={-1}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => choose(r)}
                className={cn("w-full cursor-pointer truncate rounded-lg px-2.5 py-2 text-left text-sm khmer-safe hover:bg-muted/65", i === active && "bg-accent")}
              >
                {labelOf(r)}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
