/** What people do on the pages: search, edit, choose, import, approve, sign in. */
import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AccountsPage from "@/app/accounts/page";
import CasesPage from "@/app/cases/page";
import ImportsPage from "@/app/imports/page";
import InvoicesPage from "@/app/invoices/page";
import OperatorPage from "@/app/operator/page";
import QuotesPage from "@/app/quotes/page";
import ReportsPage from "@/app/reports/page";
import SegmentsPage from "@/app/segments/page";
import SupportGrantsPage from "@/app/support-grants/page";
import TasksPage from "@/app/tasks/page";
import DashboardPage from "@/app/page";
import { AppShell } from "@/components/app-shell";
import { ANSWERS, type Any, me, open, Refused, reset } from "./harness";
import { router } from "./navigation";

vi.mock("next/navigation", () => import("./navigation"));

beforeEach(reset);
afterEach(cleanup);

const list = (path: string): Any[] => ANSWERS[path].data;
const one = (path: string, id: string): Any => ANSWERS[`${path}/${id}`].data;
const button = (name: string | RegExp) => screen.findByRole("button", { name });
const click = async (name: string | RegExp) => fireEvent.click(await button(name));
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
/** The app's own Select: a button that opens a list of options. */
async function choose(label: string | RegExp, option: string | RegExp) {
  await click(label);
  fireEvent.click(await screen.findByRole("option", { name: option }));
}

describe("a list", () => {
  it("keeps search, filter and order in the address and asks the server for them", async () => {
    const { last } = await open(TasksPage, "/tasks");
    await screen.findAllByText(list("/tasks")[0].subject);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "call" } });
    await waitFor(() => expect(last("GET")!.query.get("q")).toBe("call"));
    await choose("Status: All", /Completed/i);
    await waitFor(() => expect(last("GET")!.query.getAll("filter")).toEqual(["status:COMPLETED"]));
    await click("Due");
    await waitFor(() => expect(last("GET")!.query.get("sort")).toBe("due"));
    await click("Due");
    await waitFor(() => expect(last("GET")!.query.get("sort")).toBe("-due"));
    expect(window.location.search).toContain("q=call");
  });

  it("shows why it could not load", async () => {
    await open(TasksPage, "/tasks", { "GET /tasks": () => new Refused(503, { code: "DEPENDENCY_UNAVAILABLE", message: "Database unavailable" }) });
    expect((await screen.findByRole("alert")).textContent).toContain("Database unavailable");
  });

  it("stays closed to a role without it", async () => {
    const { sent } = await open(TasksPage, "/tasks", {}, { permissions: {} });
    expect(await screen.findByText("Your role does not include this page.")).toBeTruthy();
    expect(sent.some((s) => s.path === "/tasks")).toBe(false);
  });
});

describe("a record", () => {
  const account = list("/accounts")[0];

  it("sends only what changed, with the version that was read", async () => {
    const { last } = await open(AccountsPage, `/accounts?open=${account.id}`);
    await click("Edit");
    type(/Legal name/, "New Name Ltd");
    await click("Save");
    await waitFor(() => expect(last("PATCH")).toBeTruthy());
    expect(last("PATCH")).toMatchObject({ path: `/accounts/${account.id}`, body: { legal_name: "New Name Ltd", row_version: one("/accounts", account.id).row_version } });
    expect(Object.keys(last("PATCH")!.body)).toHaveLength(2);
  });

  it("puts the server's complaint beside its field, and keeps what was typed", async () => {
    await open(AccountsPage, `/accounts?open=${account.id}`, {
      [`PATCH /accounts/${account.id}`]: () => new Refused(422, { code: "ERR_VALIDATION_FAILED", message: "x", details: [{ field: "legal_name", message_en: "Already in use" }] }),
    });
    await click("Edit");
    type(/Legal name/, "Taken Ltd");
    await click("Save");
    expect(await screen.findByText("Already in use")).toBeTruthy();
    expect((screen.getByLabelText(/Legal name/) as HTMLInputElement).value).toBe("Taken Ltd");
  });

  it("shows its history with before and after", async () => {
    const event = { id: "h1", action: "update", actor_name: "Chan Sreyneang", created_at: "2026-12-01T02:00:00Z", reason: "Typing error", before: { legal_name: "Old" }, after: { legal_name: "New" } };
    await open(AccountsPage, `/accounts?open=${account.id}`, { [`GET /accounts/${account.id}/history`]: () => [event] });
    await click("Change history");
    const entry = (await screen.findByText("Typing error")).closest("li")!;
    expect(entry.textContent).toContain("Chan Sreyneang");
    expect(entry.textContent).toMatch(/Before.*Old.*After.*New/);
  });

  it("is chosen in a search field with the keyboard alone", async () => {
    const contacts = list("/contacts");
    const { last, writes } = await open(TasksPage, "/tasks?create=1");
    const field = screen.getByLabelText(/Contact/);
    fireEvent.focus(field);
    fireEvent.change(field, { target: { value: "so" } });
    await screen.findByRole("option", { name: new RegExp(contacts[1].full_name) });
    expect(last("GET")!.query.get("q")).toBe("so");
    fireEvent.keyDown(field, { key: "ArrowDown" });
    fireEvent.keyDown(field, { key: "Enter" });
    type(/Subject/, "Call back");
    type(/^Due/, "2027-01-05T09:00");
    fireEvent.keyDown(screen.getByLabelText(/Subject/), { key: "s", ctrlKey: true });
    await waitFor(() => expect(writes()).toHaveLength(1));
    // 09:00 in Phnom Penh
    expect(writes()[0]).toMatchObject({ path: "/tasks", body: { subject: "Call back", contact_id: contacts[1].id, owner_id: me().id } });
    expect(new Date(writes()[0].body.due).toISOString()).toBe("2027-01-05T02:00:00.000Z");
  });
});

describe("a quote", () => {
  const row = list("/quotes")[0];
  const quote = (over: Any) => ({ [`GET /quotes/${row.id}`]: () => ({ ...one("/quotes", row.id), ...over }) });
  const draft = { status: "DRAFT", is_current: true, needs_approval: false, may_approve: false, acceptance: null };

  it("takes the list price of the product that was chosen", async () => {
    const product = list("/products")[0];
    const { writes } = await open(QuotesPage, `/quotes?open=${row.id}`, quote(draft));
    await click("Add line");
    fireEvent.focus(screen.getByLabelText(/Product/));
    fireEvent.click(within(await screen.findByRole("option", { name: new RegExp(product.sku) })).getByRole("button"));
    await waitFor(() => expect((screen.getByLabelText(/Unit price/) as HTMLInputElement).value).toBe(String(one("/products", product.id).unit_price)));
    type(/Quantity/, "3");
    await click("Add line");
    await waitFor(() => expect(writes()).toHaveLength(1));
    expect(writes()[0]).toMatchObject({ path: "/quote-lines", body: { product_id: product.id, quantity: 3, parent_id: row.id } });
  });

  it("cannot be issued while a manager must still approve the discount", async () => {
    await open(QuotesPage, `/quotes?open=${row.id}`, quote({ ...draft, needs_approval: true, effective_discount_pct: "30", discount_limit_pct: "10" }));
    expect(((await button("Issue to customer")) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/The discount is 30% against the price list. Above 10%/)).toBeTruthy();
  });

  it("is reviewed, issued and signed with its version", async () => {
    const { last } = await open(QuotesPage, `/quotes?open=${row.id}`, quote({ ...draft, may_approve: true }));
    await click("Review");
    await choose(/Decision/, "Approved");
    await click("Save decision");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: `/quotes/${row.id}/approve`, body: { decision: "APPROVED" } }));
    await click("Issue to customer");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: `/quotes/${row.id}/issue`, body: { row_version: one("/quotes", row.id).row_version } }));
  });

  it("gives the customer's link once", async () => {
    await open(QuotesPage, `/quotes?open=${row.id}`, {
      ...quote({ ...draft, status: "ISSUED" }),
      [`POST /quotes/${row.id}/link`]: () => ({ url: "https://crm.test/quote-offer#abc", expires_at: "2027-01-01T00:00:00Z" }),
    });
    await click("Make a link for the customer");
    expect(await screen.findByText("https://crm.test/quote-offer#abc")).toBeTruthy();
  });
});

describe("a case", () => {
  const row = list("/cases")[0];

  it("answers the customer or keeps a private note", async () => {
    const { last } = await open(CasesPage, `/cases?open=${row.id}`, { [`GET /cases/${row.id}`]: () => ({ ...one("/cases", row.id), status: "OPEN" }) });
    fireEvent.change(await screen.findByLabelText("Message"), { target: { value: "Fixed today" } });
    await click("Save private note");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/replies", body: { case_id: row.id, message: "Fixed today", visibility: "PRIVATE" } }));
    fireEvent.change(await screen.findByLabelText("Message"), { target: { value: "It works again" } });
    await click("Send to customer");
    await waitFor(() => expect(last("POST")!.body.visibility).toBe("PUBLIC"));
  });
});

describe("a report", () => {
  const row = list("/reports").find((r) => ANSWERS[`/reports/${r.id}/run`])!;

  it("opens the records behind a figure", async () => {
    const figures = { ...ANSWERS[`/reports/${row.id}/run`].data.result, kind: "AMOUNT", groups: [{ group: "Dara", currency: "USD", value: "150", numerator: "150", denominator: "1", records: 12 }] };
    const { last } = await open(ReportsPage, `/reports?open=${row.id}`, {
      [`POST /reports/${row.id}/run`]: () => ({ result: figures }),
      [`GET /reports/${row.id}/rows`]: () => [{ ref: "OPP-7", state: "WON", happened: "2026-12-01", amount: "150", currency: "USD" }],
    });
    await click("Dara");
    expect(await screen.findByText("OPP-7")).toBeTruthy();
    expect(last("GET")!.query.toString()).toContain("group=Dara&currency=USD");
  });

  it("is saved with its period and seller as filters", async () => {
    const { last } = await open(ReportsPage, "/reports?create=1");
    type(/Title/, "Mine");
    await choose("Measure: Select...", "Win rate");
    await click("Save");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/reports", body: { title: "Mine", metric: "WIN_RATE", filters: { period: "THIS_MONTH" } } }));
  });
});

describe("a segment", () => {
  it("collects its rules", async () => {
    const { last } = await open(SegmentsPage, "/segments?create=1");
    type("Name", "Coast");
    await click("Add rule");
    await choose(/Comparison/, "is one of");
    type("Value", "Kep, Kampot ,");
    await click("Save");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/segments", body: { label: "Coast", filter_json: { rules: [{ field: "province", op: "in", value: ["Kep", "Kampot"] }] } } }));
  });
});

describe("an import", () => {
  const row = list("/imports")[0];

  it("uploads the file, then starts the import with its kind and totals", async () => {
    const { writes } = await open(ImportsPage, "/imports?create=1", { "POST /files": () => ({ file_key: "k", digest: "d" }) });
    await choose(/What the file holds/, "Deals");
    fireEvent.change(screen.getByLabelText(/CSV file/), { target: { files: [new File(["source_key\n"], "deals.csv", { type: "text/csv" })] } });
    type("Source system", "legacy");
    type("Accepted rows", "2");
    type("Total USD", "1500.50");
    fireEvent.submit((await button("Upload")).closest("form")!); // jsdom cannot see that the file was chosen
    await waitFor(() => expect(writes()).toHaveLength(2));
    expect(writes()[1]).toMatchObject({ path: "/imports", body: { file_key: "k", digest: "d", source: "legacy", kind: "DEALS", expected: { rows: "2", USD: "1500.50" } } });
  });

  it("does not offer to import while the totals differ, and takes corrected ones", async () => {
    const { last } = await open(ImportsPage, `/imports?open=${row.id}`);
    expect(await screen.findByText("Accepted rows: expected 5, found 0")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^Import \d+ valid/ })).toBeNull();
    type("Accepted rows", "1");
    await click("Save the corrected totals");
    await waitFor(() => expect(last("PATCH")!.body).toMatchObject({ expected: { rows: "1" } }));
  });
});

describe("an external invoice", () => {
  const row = list("/invoices")[0];

  it("says what differs and is closed with a reason, by those who may approve", async () => {
    const { last } = await open(InvoicesPage, `/invoices?open=${row.id}`);
    expect(await screen.findByText("The total differs from the accepted quote.")).toBeTruthy();
    fireEvent.change(document.getElementById("resolution")!, { target: { value: "Agreed by phone" } });
    await click("Close the review");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: `/invoices/${row.id}/resolve`, body: { resolution: "Agreed by phone" } }));
    cleanup();
    await open(InvoicesPage, `/invoices?open=${row.id}`, {}, { permissions: { qte: { view: true } } });
    await screen.findByText("The total differs from the accepted quote.");
    expect(screen.queryByRole("button", { name: "Close the review" })).toBeNull();
  });
});

describe("support access", () => {
  const row = list("/support-grants")[0];

  it("is approved for a branch, a role and some hours", async () => {
    const { last } = await open(SupportGrantsPage, `/support-grants?open=${row.id}`);
    await waitFor(async () => expect(((await button("Approve")) as HTMLButtonElement).disabled).toBe(false));
    type(/Hours/, "4");
    await click("Approve");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: `/support-grants/${row.id}/approve`, body: { branch_id: list("/branches")[0].id, role: "DATA_STEWARD", hours: 4, may_change: false } }));
  });

  it("opens with a one-time link that leaves the address at once", async () => {
    const { last } = await open(OperatorPage, "/operator#one-time", { "POST /support-grants/open": () => ({ access_token: "t2", user_id: "u2" }) });
    expect(window.location.hash).toBe("");
    await click("Enter the workspace");
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/"));
    expect(last("POST")!.body).toEqual({ token: "one-time" });
  });
});

describe("the frame around the pages", () => {
  const Framed = () => <AppShell><DashboardPage /></AppShell>;

  it("shows the menu of the role only, and the figures", async () => {
    await open(Framed, "/", {}, { permissions: { dashboard: { view: true }, sup: { view: true } } });
    const figure = ANSWERS["/dashboard/summary"].data[0];
    expect(await screen.findByText(figure.label)).toBeTruthy();
    const menu = [...document.querySelectorAll("aside a, nav a")].map((a) => a.getAttribute("href"));
    expect(menu).not.toContain("/accounts");
    expect(document.body.textContent).toContain("Support");
    expect(document.body.textContent).not.toContain("Quick Create"); // this role may create nothing
  });

  it("tells everyone when a support operator is signed in", async () => {
    await open(Framed, "/", {}, { support: { operator: "dara@operator.test", expires_at: "2026-12-24T10:00:00Z", may_change: false } });
    expect((await screen.findAllByRole("status")).map((s) => s.textContent).join()).toMatch(/dara@operator.test|24 Dec 2026/);
  });

  it("switches to Khmer and saves the choice", async () => {
    const { last } = await open(Framed, "/");
    const group = await screen.findByRole("group", { name: "Interface language" });
    fireEvent.click(within(group).getAllByRole("button").at(-1)!);
    await waitFor(() => expect(last("PATCH")).toMatchObject({ path: "/auth/me/language", body: { preferred_lang: "km" } }));
    expect(document.body.textContent).toMatch(/[\u1780-\u17ff]/);
  });

  it("jumps to a document by its number", async () => {
    await open(Framed, "/");
    await act(async () => void fireEvent.keyDown(window, { key: "k", ctrlKey: true }));
    const box = await screen.findByPlaceholderText("Search a name, an import number or a page...");
    fireEvent.change(box, { target: { value: "QTE-2026" } });
    fireEvent.submit(box.closest("form")!);
    await waitFor(() => expect(router.push).toHaveBeenCalledWith(expect.stringMatching(/^\/quotes\?q=QTE-2026/)));
  });

  it("lists what is new and marks it read", async () => {
    const { last } = await open(Framed, "/", { "GET /notifications": () => ({ items: [{ id: "n1", severity: "WARNING", title: "Case is late", message: "CAS-1", href: "/cases", is_read: false }] }) });
    await click(/1 unread notifications/);
    expect(await screen.findByText("Case is late")).toBeTruthy();
    await click(/Mark all/);
    await waitFor(() => expect(last("POST")!.path).toBe("/notifications/read-all"));
  });
});
