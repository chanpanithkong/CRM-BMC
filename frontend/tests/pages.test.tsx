import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import LoginPage from "@/app/login/page";
import QuoteOfferPage from "@/app/quote-offer/page";
import { AuthProvider } from "@/components/auth-provider";
import { endSession } from "@/lib/api";

let route = "/login";
const router = { replace: vi.fn(), push: vi.fn() };
vi.mock("next/navigation", () => ({ usePathname: () => route, useRouter: () => router }));

const sent: { path: string; body: Record<string, unknown> }[] = [];
const serve = (answers: Record<string, (body: Record<string, unknown>) => unknown>) =>
  vi.stubGlobal("fetch", async (path: string, o: RequestInit) => {
    const body = o.body ? JSON.parse(String(o.body)) : {};
    sent.push({ path: path.replace("/api/v1", ""), body });
    const data = answers[path.replace("/api/v1", "")]?.(body);
    return new Response(JSON.stringify(data ? { data } : { error: { code: "X", message: "Not found" } }), { status: data ? 200 : 404 });
  });

beforeEach(() => {
  sent.length = 0;
  endSession();
});
afterEach(cleanup);

const OFFER = {
  doc_no: "QTE-1", doc_date: "2026-12-01", expires: "2026-12-31", revision: 1, status: "ISSUED", language: "en", remarks: [], seller_name: "Tonle Learning", seller_city: "Phnom Penh",
  account_name: "Mekong Ltd", account_address: "Phnom Penh", contact_name: "Sok Dara", currency_code: "USD", exchange_rate: "4100", khr: null,
  lines: [{ line_no: 1, label: "Course", quantity: 2, unit_price: "500", amount: "1000" }],
  subtotal: "1000", discount_pct: "0", net: "1000", tax: "100", tax_label: "VAT", tax_pct: "10", total: "1100", can_accept: true, accepted_by: null, accepted_at: null,
};

it("lets a customer read and accept a quote with the link's token only", async () => {
  route = "/quote-offer";
  window.location.hash = "#secret-token";
  serve({
    "/quote-offers/view": () => OFFER,
    "/quote-offers/accept": (b) => ({ ...OFFER, can_accept: false, accepted_by: b.signer, accepted_at: "2026-12-02T03:00:00Z" }),
  });
  render(<AuthProvider><QuoteOfferPage /></AuthProvider>);
  const button = await screen.findByRole("button", { name: "Accept quotation" });
  expect((button as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Your full name"), { target: { value: "Sok Dara" } });
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(button);
  expect((await screen.findByRole("status")).textContent).toContain("Accepted by Sok Dara on 02 Dec 2026");
  expect(sent.at(-1)).toEqual({ path: "/quote-offers/accept", body: { token: "secret-token", signer: "Sok Dara", agreed: true } });
  expect(sent.every((s) => !s.path.includes("secret-token"))).toBe(true);
  expect(router.replace).not.toHaveBeenCalled();
});

it("explains a link that no longer works", async () => {
  route = "/quote-offer";
  serve({});
  render(<AuthProvider><QuoteOfferPage /></AuthProvider>);
  expect((await screen.findByRole("alert")).textContent).toBe("Not found");
});

it("signs in with a recovery code when the authenticator is lost", async () => {
  route = "/login";
  serve({ "/tenants/login": (b) => (b.recovery_code ? { access_token: "t", user_id: "u" } : { mfa_required: true }) });
  const { container } = render(<AuthProvider><LoginPage /></AuthProvider>);
  await waitFor(() => expect(container.querySelectorAll("form input").length).toBeGreaterThan(2));
  container.querySelectorAll("form input").forEach((i) => fireEvent.change(i, { target: { value: "a@b.test" } }));
  fireEvent.submit(container.querySelector("form")!);
  fireEvent.click(await screen.findByRole("button", { name: "Use a recovery code instead" }));
  fireEvent.change(screen.getByLabelText("Recovery code"), { target: { value: "abcd-efgh-ijkl-mnop" } });
  fireEvent.submit(container.querySelector("form")!);
  await waitFor(() => expect(sent.some((s) => s.body.recovery_code === "abcd-efgh-ijkl-mnop" && !("totp_code" in s.body))).toBe(true));
});
