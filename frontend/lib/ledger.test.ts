import { describe, expect, test } from "vitest";
import { drCr, formatDrCr, formatRatio, fyOptions, groupLabel, isBalanced, statementRows, totalAmounts } from "./ledger";
import type { FinancialStatement } from "./types";

const META = {
  fy: "2026-27",
  period: { from: "2026-04-01", to: "2026-05-31" },
  basis: "accrual",
  invoice_count: 2,
  pending_count: 1,
};

const BALANCE_SHEET: FinancialStatement = {
  columns: [
    { key: "2026-04-30", label: "As at 30 Apr 2026", from: "2026-04-01", to: "2026-04-30" },
    { key: "2026-05-31", label: "As at 31 May 2026", from: "2026-05-01", to: "2026-05-31" },
  ],
  sections: [
    {
      key: "equity",
      label: "Equity",
      rows: [
        { key: "share_capital", label: "Share capital", account_id: null, code: "", amounts: ["500000.00", "500000.00"] },
        { key: "surplus", label: "Surplus in P&L", account_id: null, code: "", amounts: ["-45000.00", "-43000.00"] },
      ],
      total: ["455000.00", "457000.00"],
    },
  ],
  totals: [
    { key: "total_assets", label: "Total assets", account_id: null, code: "", amounts: ["520800.00", "563800.00"] },
    { key: "difference", label: "Difference", account_id: null, code: "", amounts: ["0.00", "0.00"] },
  ],
  meta: META,
};

describe("drCr", () => {
  test("positive is a debit, negative a credit, zero has no side", () => {
    expect(drCr("511800.00")).toEqual({ amount: "511800.00", side: "Dr" });
    expect(drCr("-5000.5")).toEqual({ amount: "5000.50", side: "Cr" });
    expect(drCr("0.00")).toEqual({ amount: "0.00", side: "" });
  });

  test("formats with Indian grouping and the side", () => {
    expect(formatDrCr("-123456.78")).toBe("₹1,23,456.78 Cr");
    expect(formatDrCr("0")).toBe("₹0.00");
  });
});

describe("statementRows", () => {
  test("flattens sections into header, rows, subtotal, then the statement totals", () => {
    const rows = statementRows(BALANCE_SHEET);
    expect(rows.map((r) => r.kind)).toEqual(["section", "row", "row", "subtotal", "total", "total"]);
    expect(rows[3]).toMatchObject({ label: "Total equity", amounts: ["455000.00", "457000.00"] });
    expect(rows[2]).toMatchObject({ key: "equity.surplus", accountId: null });
  });

  test("totalAmounts finds a named total or returns none", () => {
    expect(totalAmounts(BALANCE_SHEET, "total_assets")).toEqual(["520800.00", "563800.00"]);
    expect(totalAmounts(BALANCE_SHEET, "missing")).toEqual([]);
  });
});

describe("isBalanced", () => {
  test("true only when every column's difference is exactly zero", () => {
    expect(isBalanced(BALANCE_SHEET)).toBe(true);
    const off = {
      ...BALANCE_SHEET,
      totals: [{ key: "difference", label: "Difference", account_id: null, code: "", amounts: ["0.00", "0.01"] }],
    };
    expect(isBalanced(off)).toBe(false);
  });
});

describe("formatRatio", () => {
  test("null is a dash, never a number", () => {
    expect(formatRatio({ value: null, unit: "x" })).toBe("—");
  });
  test("units", () => {
    expect(formatRatio({ value: "77.03", unit: "x" })).toBe("77.03×");
    expect(formatRatio({ value: "-9.0", unit: "pct" })).toBe("-9.0%");
    expect(formatRatio({ value: "517000.00", unit: "inr" })).toBe("₹5,17,000.00");
  });
});

describe("fyOptions and groupLabel", () => {
  test("current FY first, then earlier ones", () => {
    expect(fyOptions("2026-11-30").map((o) => o.value)).toEqual(["2026-27", "2025-26", "2024-25"]);
    expect(fyOptions("2027-03-31", 1)).toEqual([{ value: "2026-27", label: "FY 2026-27" }]);
  });
  test("group labels fall back to the key", () => {
    expect(groupLabel("trade_receivables")).toBe("Trade receivables");
    expect(groupLabel("unknown")).toBe("unknown");
  });
});
