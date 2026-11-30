import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { renderWithClient } from "@/lib/test-utils";
import { PracticeView } from "./practice-view";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const ME = { user: { id: "u1", email: "ca@firm.example", full_name: "" }, org: { id: "firm" }, role: "owner", orgs: [{ id: "firm", name: "Firm", role: "owner" }, { id: "acme", name: "Acme", role: "accountant" }] };
const ROWS = [
  { id: "acme", name: "Acme Traders", role: "accountant", gstins: ["27AAPFU0939F1ZV"], invoices_awaiting_review: 7, receivables: "1234567.50", payables: "0.00", next_gst_due: { return: "GSTR-3B", period: "2026-10", due: "2026-11-20" }, open_action_items: 3, overdue_action_items: 1 },
  { id: "firm", name: "Firm", role: "owner", gstins: [], invoices_awaiting_review: 0, receivables: "0.00", payables: "0.00", next_gst_due: null, open_action_items: 0, overdue_action_items: 0 },
];

function json(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
}

function mockFetch() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if (url.includes("/api/auth/me") && init?.method === "POST") return json({ ok: true });
    if (url.includes("/api/auth/me")) return json(ME);
    if (url.includes("/api/practice/clients")) return json(ROWS);
    return new Response(JSON.stringify({ title: "Not found", status: 404 }), { status: 404 });
  });
}

afterEach(() => {
  vi.restoreAllMocks();
  push.mockReset();
});

describe("PracticeView (§16.3)", () => {
  test("one row per client with INR money, GST due and overdue actions", async () => {
    mockFetch();
    renderWithClient(<PracticeView />);
    expect(await screen.findByText("Acme Traders")).toBeInTheDocument();
    expect(screen.getByText("₹12,34,567.50")).toBeInTheDocument();
    expect(screen.getByText("· 20 Nov 2026")).toBeInTheDocument();
    expect(screen.getByText("No GSTIN")).toBeInTheDocument();
    expect(screen.getByText("· 1 overdue")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /Add client/ })).toBeInTheDocument();
  });

  test("clicking a client switches org, then opens its dashboard", async () => {
    // Arrange
    const fetchSpy = mockFetch();
    renderWithClient(<PracticeView />);
    await screen.findByRole("button", { name: /Add client/ }); // me loaded

    // Act
    fireEvent.click(await screen.findByRole("button", { name: "Acme Traders" }));

    // Assert
    await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard"));
    const switchCall = fetchSpy.mock.calls.find(([, init]) => init?.method === "POST");
    expect(JSON.parse(String(switchCall?.[1]?.body))).toEqual({ org_id: "acme" });
  });

  test("the current org opens without a switch", async () => {
    const fetchSpy = mockFetch();
    renderWithClient(<PracticeView />);
    await screen.findByRole("button", { name: /Add client/ });
    fireEvent.click(await screen.findByRole("button", { name: "Firm" }));
    expect(push).toHaveBeenCalledWith("/dashboard");
    expect(fetchSpy.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
  });
});
