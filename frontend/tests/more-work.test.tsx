/** The remaining pages with work of their own, and the frame's menus. */
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AccountPage from "@/app/account/page";
import AccountsPage from "@/app/accounts/page";
import JobsPage from "@/app/jobs/page";
import LoginPage from "@/app/login/page";
import NotificationsPage from "@/app/notifications/page";
import DashboardPage from "@/app/page";
import OfferPage from "@/app/quotes/[id]/offer/page";
import QuotesPage from "@/app/quotes/page";
import SegmentsPage from "@/app/segments/page";
import TasksPage from "@/app/tasks/page";
import UnsubscribePage from "@/app/unsubscribe/page";
import UsersPage from "@/app/users/page";
import { AppShell } from "@/components/app-shell";
import { ANSWERS, type Any, me, open, Refused, reset } from "./harness";
import { router } from "./navigation";

vi.mock("next/navigation", () => import("./navigation"));

beforeEach(reset);
afterEach(cleanup);

const list = (path: string): Any[] => ANSWERS[path].data;
const click = async (name: string | RegExp) => fireEvent.click(await screen.findByRole("button", { name }));
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

describe("my account", () => {
  it("changes the password, and says why when it is refused", async () => {
    let refuse = true;
    const { last } = await open(AccountPage, "/account", {
      "POST /auth/change-password": () => (refuse ? new Refused(422, { code: "WEAK", message: "This password was leaked before" }) : {}),
    });
    type("Current password", "Old password 1");
    type("New password", "New password 1");
    await click("Save");
    expect((await screen.findByRole("alert")).textContent).toBe("This password was leaked before");
    expect((screen.getByLabelText("New password") as HTMLInputElement).value).toBe("New password 1");
    refuse = false;
    await click("Save");
    expect((await screen.findByRole("status")).textContent).toBe("Password changed");
    expect(last("POST")!.body).toEqual({ current_password: "Old password 1", new_password: "New password 1" });
    expect((screen.getByLabelText("New password") as HTMLInputElement).value).toBe("");
  });

  it("ends one session or all others, with the password", async () => {
    const at = "2026-12-24T08:00:00Z";
    const row = (id: string, user_agent: string | null, current = false) => ({ id, user_agent, current, created_at: at, last_seen_at: at, ip_address: "10.0.0.1" });
    const rows = [row("a", "Mozilla/5.0 (Windows NT 10.0) Chrome/140 Safari/537", true), row("b", "Mozilla/5.0 (iPhone; CPU iPhone OS 18 like Mac OS X) Version/18 Safari/604"), row("c", null)];
    let refuse = true;
    const { last } = await open(AccountPage, "/account", {
      "GET /auth/sessions": () => rows,
      "POST /auth/sessions/end": () => (refuse ? new Refused(422, { code: "INVALID_CREDENTIALS", message: "Current password is incorrect" }) : { ended: 1 }),
    });
    expect(await screen.findByText("Chrome · Windows")).toBeTruthy();
    expect(screen.getByText("Safari · iOS")).toBeTruthy();
    expect(screen.getByText("Unknown device")).toBeTruthy();
    const buttons = screen.getAllByRole("button", { name: "End" });
    expect(buttons).toHaveLength(2); // not for this device
    fireEvent.click(buttons[0]);
    type("Your password", "Secret 1");
    const send = () => fireEvent.submit(screen.getByLabelText("Your password").closest("form")!);
    send();
    expect((await screen.findByRole("alert")).textContent).toBe("Current password is incorrect");
    refuse = false;
    send();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(last("POST")!.body).toEqual({ current_password: "Secret 1", session_id: "b" });
    await click("End all others");
    expect(screen.queryByRole("alert")).toBeNull();
    type("Your password", "Secret 1");
    send();
    await waitFor(() => expect(last("POST")!.body).toEqual({ current_password: "Secret 1" }));
  });

  it("makes new recovery codes and copies them", async () => {
    const copy = vi.fn(async () => undefined);
    vi.stubGlobal("navigator", Object.assign(Object.create(navigator), { clipboard: { writeText: copy } }));
    await open(AccountPage, "/account", { "POST /auth/recovery-codes": () => ({ recovery_codes: ["aaaa-1", "bbbb-2"] }) }, { recovery_codes_left: 2 });
    expect(screen.getByText("2 of 10 codes are left.")).toBeTruthy();
    type(/Authenticator Code/, "123456");
    await click("Make new codes");
    expect(await screen.findByText("bbbb-2")).toBeTruthy();
    await click("Copy");
    expect(copy).toHaveBeenCalledWith("aaaa-1\nbbbb-2");
    vi.unstubAllGlobals();
  });
});

describe("contacts of an account", () => {
  const row = list("/accounts")[0];
  const pair = { contact_id: "c1", contact_name: "Sok Dara", candidate_id: "c2", candidate_name: "Dara Sok", basis: "SHARED_VERIFIED_CHANNEL" };

  it("are compared, then merged by a data steward with a reason", async () => {
    const { last } = await open(AccountsPage, `/accounts?open=${row.id}`, { [`POST /accounts/${row.id}/match`]: () => ({ candidates: [pair] }) }, { role: "DATA_STEWARD" });
    await click("Find possible duplicates");
    await click("Review");
    const merge = await screen.findByRole("button", { name: "Merge" });
    expect((merge as HTMLButtonElement).disabled).toBe(true);
    type("Reason", "Same person");
    fireEvent.click(merge);
    await waitFor(() => expect(last("POST")).toMatchObject({ path: `/accounts/${row.id}/merge`, body: { survivor_id: "c1", retired_id: "c2", reason: "Same person" } }));
    expect((await screen.findByRole("status")).textContent).toContain("Contacts merged");
  });

  it("cannot be merged by a seller", async () => {
    await open(AccountsPage, `/accounts?open=${row.id}`, { [`POST /accounts/${row.id}/match`]: () => ({ candidates: [pair] }) }, { role: "SALES_REPRESENTATIVE" });
    await click("Find possible duplicates");
    await screen.findByText(/Dara Sok/);
    expect(screen.queryByRole("button", { name: "Merge" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Review" })).toBeNull();
  });
});

describe("a user", () => {
  const row = { ...list("/users")[0], id: "someone", active: true, mfa_enabled: true };

  it("is disabled only with a reason", async () => {
    const { last } = await open(UsersPage, "/users?open=someone", { "GET /users/someone": () => row });
    const disable = (await screen.findByRole("button", { name: "Disable and end all sessions" })) as HTMLButtonElement;
    expect(disable.disabled).toBe(true);
    type(/Reason \(recorded/, "Left the company");
    fireEvent.click(disable);
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/tenants/disable", body: { user_id: "someone", reason: "Left the company" } }));
    await waitFor(() => expect((screen.getByLabelText(/Reason \(recorded/) as HTMLInputElement).value).toBe(""));
    type(/Reason \(recorded/, "New phone");
    await click("Reset authenticator");
    await waitFor(() => expect(last("POST")!.path).toBe("/users/someone/reset-mfa"));
  });
});

describe("a task", () => {
  const row = { ...list("/tasks")[0], id: "t", status: "OPEN", reminders: [{ id: "r", fire_at: "2026-12-25T02:00:00Z", recipient_name: "Chan Sreyneang", state: "PENDING" }] };

  it("is completed, moved and given reminders", async () => {
    const { last } = await open(TasksPage, "/tasks?open=t", { "GET /tasks/t": () => row });
    expect(await screen.findByText(/25 Dec 2026, 09:00 · Chan Sreyneang/)).toBeTruthy();
    await click("Reschedule");
    type(/New due time/, "2027-02-01T10:30");
    await click("Reschedule");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/tasks/t/reschedule", body: { due: "2027-02-01T03:30:00.000Z", row_version: row.row_version } }));
    await click("Add reminder");
    type(/Remind at/, "2027-02-01T09:00");
    await click("Save");
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/reminders", body: { task_id: "t", recipient_id: row.owner_id } }));
    await click("Complete");
    await click("Complete");
    await waitFor(() => expect(last("POST")!.path).toBe("/tasks/t/complete"));
  });
});

describe("a quote line", () => {
  const row = list("/quotes")[0];
  const line = { id: "l1", label: "Course", quantity: 2, unit_price: "450", list_price: "500", amount: "900", row_version: 4 };

  it("is changed or removed with its own version", async () => {
    const { last } = await open(QuotesPage, `/quotes?open=${row.id}`, {
      [`GET /quotes/${row.id}`]: () => ({ ...ANSWERS[`/quotes/${row.id}`].data, status: "DRAFT", is_current: true, needs_approval: false, lines: [line] }),
    });
    expect(await screen.findByText(/List price: USD 500.00/)).toBeTruthy();
    const cells = screen.getByText(/List price: USD 500.00/).closest("tr")!;
    fireEvent.click(within(cells).getByRole("button", { name: "Edit" }));
    type(/Quantity/, "5");
    await click("Save");
    await waitFor(() => expect(last("PATCH")).toMatchObject({ path: "/quote-lines/l1", body: { quantity: 5, row_version: 4 } }));
    await screen.findByRole("button", { name: "Add line" });
    fireEvent.click(within(screen.getByText(/List price: USD 500.00/).closest("tr")!).getByRole("button", { name: "Remove" }));
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/quote-lines/l1/remove", body: { row_version: 4 } }));
  });

  it("is on the customer's printed copy", async () => {
    const offer = {
      doc_no: "QTE-9", doc_date: "2026-12-01", expires: "2026-12-31", revision: 1, status: "ISSUED", language: "km", remarks: ["Books included"], seller_name: "Tonle", seller_city: "Phnom Penh",
      account_name: "Mekong", account_address: "Kep", contact_name: "Dara", currency_code: "USD", exchange_rate: "4100", khr: "4100000", lines: [{ line_no: 1, label: "Course", quantity: 2, unit_price: "500", amount: "1000" }],
      subtotal: "1000", discount_pct: "10", net: "900", tax: "90", tax_label: "VAT", tax_pct: "10", total: "990",
    };
    const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
    const { container } = await open(OfferPage, "/quotes/q9/offer", { "GET /quotes/q9/offer": () => offer });
    await click("Print or save as PDF");
    expect(print).toHaveBeenCalled();
    expect(container.textContent).toContain("USD 990.00");
    expect(container.textContent).toContain("USD -100.00");
    expect(container.textContent).toContain("KHR 4,100,000");
    expect(container.textContent).toMatch(/[\u1780-\u17ff].* \/ Quotation/);
    expect(document.title).toBe("QTE-9");
  });
});

describe("a segment", () => {
  const row = list("/segments")[0];
  it("shows its rules in words and who would be written to", async () => {
    const { last } = await open(SegmentsPage, `/segments?open=${row.id}`, {
      [`GET /segments/${row.id}`]: () => ({ ...row, filter_json: { rules: [{ field: "account_id", op: "eq", value: list("/accounts")[0].id }, { field: "province", op: "in", value: ["Kep", "Kampot"] }] } }),
      [`GET /segments/${row.id}/preview`]: () => ({ matched: 9, duplicates: 1, without_permission: 3, recipients: 5, sample: [{ contact_name: "Dara", medium: "EMAIL", address: "d***@x.test" }] }),
    });
    expect(await screen.findByText(list("/accounts")[0].legal_name)).toBeTruthy();
    expect(screen.getByText("Kep, Kampot")).toBeTruthy();
    expect(await screen.findByText(/Without permission: 3/)).toBeTruthy();
    await click("Edit segment");
    fireEvent.click((await screen.findAllByRole("button", { name: "Remove rule" }))[0]);
    await click("Save");
    await waitFor(() => expect(last("PATCH")!.body).toMatchObject({ row_version: row.row_version, filter_json: { rules: [{ field: "province", op: "in", value: ["Kep", "Kampot"] }] } }));
  });
});

describe("pages outside the lists", () => {
  it("show failing background work", async () => {
    await open(JobsPage, "/jobs", {
      "GET /jobs": () => ({
        failing: [{ id: "1", job_name: "campaigns", failures: 3, last_error: "OSError", next_attempt_at: "2026-12-24T03:00:00Z" }],
        runs: [{ id: "2", job_name: "retention", run_on: "2026-12-23", status: "SUCCESS", summary: "0 rows" }],
      }),
    });
    expect(await screen.findByText("3 failures")).toBeTruthy();
    expect(screen.getByText("OSError")).toBeTruthy();
    expect(screen.getByText("0 rows")).toBeTruthy();
  });

  it("list notifications and mark them read", async () => {
    const items = [{ id: "n1", severity: "CRITICAL", title: "Case is late", message: "CAS-1", href: "/cases", is_read: false, created_at: "2026-12-24T01:00:00Z" }];
    const { writes } = await open(NotificationsPage, "/notifications", { "GET /notifications": () => ({ items }) });
    await click("Mark read");
    await click("Mark all read");
    await waitFor(() => expect(writes().map((w) => w.path)).toEqual(["/notifications/n1/read", "/notifications/read-all"]));
  });

  it("stop promotions only when the button is pressed", async () => {
    const { writes } = await open(UnsubscribePage, "/unsubscribe#tok", { "POST /unsubscribe": () => ({ sender: "Tonle", address: "d***@x.test" }) });
    expect(writes()).toEqual([]);
    await click("Stop these messages");
    expect((await screen.findByRole("status")).textContent).toContain("Tonle will send no more promotions to d***@x.test");
    expect(writes()[0].body).toEqual({ token: "tok" });
  });

  it("say so when the link is empty", async () => {
    await open(UnsubscribePage, "/unsubscribe");
    expect(await screen.findByText("This link is not valid")).toBeTruthy();
  });
});

describe("signing in", () => {
  it("sets up an authenticator and shows the recovery codes before entering", async () => {
    const { container, last } = await open(LoginPage, "/login", {
      "GET /auth/me": () => new Refused(401, { code: "UNAUTHENTICATED", message: "Sign in" }),
      "POST /users/user/refresh": () => new Refused(401, { code: "UNAUTHENTICATED", message: "Sign in" }),
      "POST /tenants/login": () => ({ mfa_enrollment_required: true, enrollment_token: "enrol" }),
      "POST /auth/mfa/enroll": () => ({ secret: "SECRETKEY", qr: "data:image/png;base64,AAAA" }),
      "POST /auth/mfa/confirm": () => ({ access_token: "t", user_id: "u", recovery_codes: ["cccc-3"] }),
    });
    const form = container.querySelector("form")!;
    form.querySelectorAll("input").forEach((i) => fireEvent.change(i, { target: { value: "a@b.test" } }));
    fireEvent.submit(form);
    expect(await screen.findByText(/SECRETKEY/)).toBeTruthy();
    const code = [...form.querySelectorAll("input")].at(-1)!;
    fireEvent.change(code, { target: { value: "123456" } });
    fireEvent.submit(form);
    expect(await screen.findByText("cccc-3")).toBeTruthy();
    expect(last("POST")).toMatchObject({ path: "/auth/mfa/confirm", body: { enrollment_token: "enrol", code: "123456" } });
  });
});

describe("the frame's menus", () => {
  const Framed = () => <AppShell><DashboardPage /></AppShell>;
  const two = [{ id: me().branch_id, branch_code: "PP", city: "Phnom Penh", role: "SALES_MANAGER" }, { id: "b2", branch_code: "SR", city: "Siem Reap", role: "SALES_MANAGER" }];

  it("switch the branch", async () => {
    const { last } = await open(Framed, "/", {}, { branches: two });
    await click("Active Branch");
    fireEvent.click(await screen.findByRole("option", { name: /Siem Reap/ }));
    await waitFor(() => expect(last("POST")).toMatchObject({ path: "/auth/switch-branch", body: { branch_id: "b2" } }));
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/"));
  });

  it("say why the branch could not be switched", async () => {
    await open(Framed, "/", { "POST /auth/switch-branch": () => new Refused(403, { code: "PERMISSION_DENIED", message: "No role there" }) }, { branches: two });
    await click("Active Branch");
    fireEvent.click(await screen.findByRole("option", { name: /Siem Reap/ }));
    expect((await screen.findByRole("alert")).textContent).toContain("No role there");
  });

  it("change the look and remember it", async () => {
    await open(Framed, "/");
    await click(/Account menu/);
    await click("Dark");
    fireEvent.click(screen.getAllByRole("button", { name: /accent$/ })[1]);
    fireEvent.click(screen.getAllByRole("button", { name: /text$|Large|Small/i }).at(-1)!);
    expect(localStorage.getItem("app.theme")).toBe("dark");
    expect(localStorage.getItem("app.accent")).toBeTruthy();
    expect(localStorage.getItem("app.text")).toBeTruthy();
    await click("Keyboard shortcuts");
    expect(await screen.findByRole("dialog")).toBeTruthy();
    fireEvent.keyDown(window, { key: "/", ctrlKey: true });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("fold the menu, offer new records and sign out", async () => {
    const { last } = await open(Framed, "/");
    await click("Toggle sidebar");
    expect(localStorage.getItem("app.sidebar")).toBeTruthy();
    await click("Toggle sidebar");
    fireEvent.click(document.querySelector("nav button")!);
    expect(localStorage.getItem("app.sections")).toContain("true");
    fireEvent.click(document.querySelector("header [aria-haspopup=menu]")!);
    expect((await screen.findByRole("menu")).querySelectorAll("a").length).toBeGreaterThan(3);
    fireEvent.mouseDown(document.body);
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());
    await click(/Account menu/);
    await click(/log ?out|sign out/i);
    await waitFor(() => expect(last("POST")!.path).toBe(`/users/${me().id}/logout`));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
  });
});
