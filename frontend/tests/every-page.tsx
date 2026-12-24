/// <reference types="vite/client" />
/** Every page opens with real answers of the API, shows its records and one record in full, in both languages. */
import { cleanup, fireEvent, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { translate } from "@/lib/i18n";
import { NAV_GROUPS } from "@/lib/nav";
import { ANSWERS, type Any, open, reset } from "./harness";

const files = import.meta.glob<{ default: React.ComponentType }>("../src/app/*/page.tsx");
const PAGES = NAV_GROUPS.flatMap((g) => g.items.map((i) => i.href)).filter((h) => h !== "/" && h !== "/jobs");
/** What a value that was forgotten or misread looks like on the screen. */
const BROKEN = /undefined|NaN|\[object Object\]|Invalid Date/;

// Queries by role are slow in jsdom, so these many tests look elements up directly.
const heading = () => document.querySelector("h1")!.textContent;
const dialog = () => document.querySelector("[role=dialog]")!;

/** One part of the pages per test file, so that they run side by side. */
export function checkPages(part: number, parts: number) {
  beforeEach(reset);
  afterEach(cleanup);

  describe.each(PAGES.filter((_, i) => i % parts === part))("%s", (href) => {
    const load = async () => (await files[`../src/app${href}/page.tsx`]()).default;

    it("lists its records and opens one", async () => {
      const complain = vi.spyOn(console, "error");
      const Page = await load();
      const rows: Any[] = ANSWERS[href].data;
      const { container, unknown } = await open(Page, href);
      await waitFor(() => expect(container.querySelectorAll("tbody tr").length).toBe(rows.length));
      expect(heading()).toBeTruthy();
      expect(container.textContent).not.toMatch(BROKEN);

      fireEvent.click(container.querySelector("tbody tr button")!);
      await waitFor(() => expect(dialog()?.querySelectorAll("dt").length).toBeGreaterThan(1));
      await waitFor(() => expect(dialog().textContent).not.toContain("Loading data..."));
      expect(dialog().textContent).not.toMatch(BROKEN);
      expect(new URLSearchParams(window.location.search).get("open")).toBe(rows[0].id);
      expect(unknown).toEqual([]);
      expect(complain.mock.calls.map((c) => String(c[0]))).toEqual([]);
    });

    it("reads in Khmer, and its form says what is missing", async () => {
      const Page = await load();
      localStorage.setItem("app.lang", "km");
      const { container, writes } = await open(Page, `${href}?create=1`, {}, { preferred_lang: "km" });
      await waitFor(() => expect(container.querySelectorAll("tbody tr").length).toBe(ANSWERS[href].data.length));
      expect(heading()).toMatch(/[\u1780-\u17ff]/);
      const form = dialog()?.querySelector("form");
      if (!form) return; // records of this page are made elsewhere
      expect(form.querySelector("button[type=submit]")!.textContent).toMatch(/[\u1780-\u17ff]/);
      if (form.noValidate) {
        fireEvent.submit(form);
        await waitFor(() => expect(form.textContent).toContain(translate("This field is required", "km")));
        expect(writes()).toEqual([]);
      }
    });
  });
}
