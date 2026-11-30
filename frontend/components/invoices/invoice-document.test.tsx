import { render, screen, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { InvoiceDetail } from "@/lib/types";
import { InvoiceDocument } from "./invoice-document";

const block = (name: string, extra: Partial<InvoiceDetail["letterhead"]["seller"]> = {}) => ({
  name, address: "", gstin: "", state: "", phone: "", email: "", website: "", udyam_no: "", ...extra,
});

function invoice(overrides: Partial<InvoiceDetail>): InvoiceDetail {
  // Arrange helper: only the fields the document reads; the generated type is much wider.
  return {
    invoice_number: "RIOT/26-27/0316",
    invoice_date: "2026-11-23",
    due_date: "2026-12-15",
    direction: "outward",
    supply_type: "inter",
    payment_terms: "",
    notes: "",
    taxable_value: "320000.00",
    cgst: "0.00", sgst: "0.00", igst: "57600.00", cess: "0.00", round_off: "0.00",
    total: "377600.00",
    lines: [{ id: "l1", line_no: 1, description: "Software licence", hsn_sac: "997331", quantity: "1", uom: "", unit_price: "320000.00", taxable_value: "320000.00", rate: "18", cgst: "0.00", sgst: "0.00", igst: "57600.00" }],
    letterhead: {
      seller: block("Renata Envirocom Private Limited", { gstin: "07AAECR9061P1ZP", address: "BE-22, Shalimar Bagh\nDelhi 110088" }),
      bill_to: block("Interface Micro Systems", { gstin: "06AAAFI2489M1Z2", state: "Haryana (06)" }),
      ship_to: block("Interface Micro Systems", { address: "Plot 519, Sector 20" }),
      place_of_supply: "Haryana (06)",
      terms: "GST extra. 50% payment in advance.",
    },
    ...overrides,
  } as unknown as InvoiceDetail;
}

describe("InvoiceDocument", () => {
  test("a sale carries the Renata logo, seller block, both parties and the total in words", () => {
    render(<InvoiceDocument invoice={invoice({})} />);

    expect(screen.getAllByRole("img", { name: "Renata IoT" }).length).toBeGreaterThan(0);
    expect(screen.getByRole("heading", { name: "Tax Invoice" })).toBeInTheDocument();
    expect(screen.getByText("GSTIN 07AAECR9061P1ZP")).toBeInTheDocument();
    expect(screen.getByText("Bill To")).toBeInTheDocument();
    expect(screen.getByText("Ship To")).toBeInTheDocument();
    expect(screen.getAllByText(": Haryana (06)").length).toBe(1);
    expect(screen.getByText("Indian Rupee Three Lakh Seventy Seven Thousand Six Hundred Only")).toBeInTheDocument();
    expect(screen.getByText("GST extra. 50% payment in advance.")).toBeInTheDocument();
    expect(screen.getByText("For Renata Envirocom Private Limited")).toBeInTheDocument();
  });

  test("dates print as dd/mm/yyyy, like the Zoho reference", () => {
    render(<InvoiceDocument invoice={invoice({})} />);
    expect(screen.getByText(": 23/11/2026")).toBeInTheDocument();
    expect(screen.getByText(": 15/12/2026")).toBeInTheDocument();
  });

  test("inter-state shows one IGST column at the full rate", () => {
    render(<InvoiceDocument invoice={invoice({})} />);
    const table = screen.getByRole("table");

    expect(within(table).getByText("IGST")).toBeInTheDocument();
    expect(within(table).queryByText("CGST")).not.toBeInTheDocument();
    expect(within(table).getByText("18%")).toBeInTheDocument();
  });

  test("intra-state splits the rate into CGST and SGST halves", () => {
    const intra = invoice({
      supply_type: "intra", cgst: "900.00", sgst: "900.00", igst: "0.00", taxable_value: "10000.00", total: "11800.00",
      lines: [{ id: "l1", line_no: 1, description: "Widget", hsn_sac: "8543", quantity: "1", uom: "", unit_price: "10000.00", taxable_value: "10000.00", rate: "18", cgst: "900.00", sgst: "900.00", igst: "0.00" }],
    } as Partial<InvoiceDetail>);
    render(<InvoiceDocument invoice={intra} />);
    const table = screen.getByRole("table");

    expect(within(table).getByText("CGST")).toBeInTheDocument();
    expect(within(table).getByText("SGST")).toBeInTheDocument();
    expect(within(table).getAllByText("9%")).toHaveLength(2);
  });

  test("a vendor's bill has no Renata logo and is titled as a purchase", () => {
    render(<InvoiceDocument invoice={invoice({ direction: "inward" })} />);

    expect(screen.queryByRole("img", { name: "Renata IoT" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Purchase Invoice" })).toBeInTheDocument();
  });
});
