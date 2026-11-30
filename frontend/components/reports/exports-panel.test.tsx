import { screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { ApiError } from "@/lib/api";
import { renderWithClient } from "@/lib/test-utils";
import type { Gstr1Precheck } from "@/lib/types";
import { ExportsPanel } from "./exports-panel";

const apiMock = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/lib/api")>()), api: apiMock }));

const RANGE = { from: "2026-07-01", to: "2026-07-31" };
const clean: Gstr1Precheck = { period: "072026", invoice_count: 4, errors: [], warnings: [] };
const igstOnIntra = {
  invoice_id: "4b1d0c3e-0000-4000-8000-000000000020",
  invoice_number: "NX-020",
  party: "Pune Buyer",
  code: "IGST_ON_INTRA_STATE",
  message: "IGST ₹1800.00 charged on an intra-state supply (supplier state 27, place of supply 27); intra-state supplies take CGST + SGST",
};
const posOverride = {
  invoice_id: "4b1d0c3e-0000-4000-8000-000000000021",
  invoice_number: "NX-021",
  party: "Bengaluru Buyer",
  code: "POS_DIFFERS_FROM_RECIPIENT_STATE",
  message: "Place of supply 27 differs from the recipient GSTIN's state 29.",
};

afterEach(() => apiMock.mockReset());

function renderPanel() {
  renderWithClient(<ExportsPanel defaultMonth="2026-07-31" range={RANGE} />);
}

describe("ExportsPanel GSTR-1 pre-filing check", () => {
  test("clean period: export link is enabled and the check says so", async () => {
    apiMock.mockResolvedValue(clean);
    renderPanel();
    const link = await screen.findByRole("link", { name: /GSTR-1 JSON/ });
    expect(link).toHaveAttribute("href", "/api/exports/gstr1?period=072026");
    expect(apiMock).toHaveBeenCalledWith("/api/exports/gstr1/precheck?period=072026");
    expect(screen.getByText(/Pre-filing check passed · 4 invoices/)).toBeInTheDocument();
  });

  test("errors disable the export and link each bad invoice", async () => {
    apiMock.mockResolvedValue({ ...clean, errors: [igstOnIntra], warnings: [posOverride] });
    renderPanel();
    const alert = await screen.findByRole("alert");
    expect(screen.getByRole("button", { name: /GSTR-1 JSON/ })).toBeDisabled();
    expect(screen.queryByRole("link", { name: /GSTR-1 JSON/ })).not.toBeInTheDocument();
    expect(alert).toHaveTextContent("1 invoice blocks GSTR-1");
    expect(alert).toHaveTextContent("IGST ₹1800.00 charged on an intra-state supply");
    expect(screen.getByRole("link", { name: "NX-020" })).toHaveAttribute("href", `/invoices/${igstOnIntra.invoice_id}`);
    expect(screen.getByRole("link", { name: "NX-021" })).toHaveAttribute("href", `/invoices/${posOverride.invoice_id}`);
  });

  test("warnings alone leave the export enabled", async () => {
    apiMock.mockResolvedValue({ ...clean, warnings: [posOverride] });
    renderPanel();
    expect(await screen.findByRole("link", { name: /GSTR-1 JSON/ })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("1 warning to confirm");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  test("a failed check keeps the export disabled and shows why", async () => {
    apiMock.mockRejectedValue(new ApiError({ title: "Request failed", status: 400, detail: "the organisation has no GSTIN profile" }));
    renderPanel();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("no GSTIN profile"));
    expect(screen.getByRole("button", { name: /GSTR-1 JSON/ })).toBeDisabled();
  });
});
