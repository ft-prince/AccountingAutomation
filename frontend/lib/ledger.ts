"use client";

// PROJECT_SPECS §15 — general ledger and the automated statements. Shapes come from the generated
// OpenAPI types (lib/types.gen.ts via lib/types.ts); money is a decimal string and is only ever
// touched through big.js.
import Big from "big.js";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { formatINR } from "@/lib/money";
import { fiscalYearLabel, fiscalYearStartYear } from "@/lib/periods";
import { buildQuery, type Paginated } from "@/lib/query";
import type {
  AccountStatement,
  FinancialStatement,
  LedgerAccount,
  LedgerGroup,
  OpeningBalanceResult,
  Ratio,
  Ratios,
  StatementLine,
  TrialBalance,
} from "@/lib/types";

export const LEDGER_KEY = "ledger";
const STATEMENT_STALE_MS = 30_000;

/** §15.2 groups in Schedule III order. Keys are checked against the generated GroupEnum. */
export const LEDGER_GROUPS: readonly { value: LedgerGroup; label: string }[] = [
  { value: "share_capital", label: "Share capital" },
  { value: "other_equity", label: "Other equity" },
  { value: "borrowings", label: "Borrowings" },
  { value: "trade_payables", label: "Trade payables" },
  { value: "other_current_liabilities", label: "Other current liabilities" },
  { value: "property_plant_equipment", label: "Property, plant and equipment" },
  { value: "trade_receivables", label: "Trade receivables" },
  { value: "other_current_assets", label: "Other current assets" },
  { value: "cash_and_equivalents", label: "Cash and cash equivalents" },
  { value: "revenue_from_operations", label: "Revenue from operations" },
  { value: "other_income", label: "Other income" },
  { value: "direct_expenses", label: "Direct expenses" },
  { value: "other_expenses", label: "Other expenses" },
];

export function groupLabel(group: string): string {
  return LEDGER_GROUPS.find((g) => g.value === group)?.label ?? group;
}

// ---- pure helpers ---------------------------------------------------------------------------

export type BalanceSide = "Dr" | "Cr" | "";

/** Signed balance (+ debit / − credit) → absolute amount and side. "0.00" has no side. */
export function drCr(balance: string): { amount: string; side: BalanceSide } {
  const value = new Big(balance);
  const side: BalanceSide = value.gt(0) ? "Dr" : value.lt(0) ? "Cr" : "";
  return { amount: value.abs().toFixed(2), side };
}

export function formatDrCr(balance: string): string {
  const { amount, side } = drCr(balance);
  return side ? `${formatINR(amount)} ${side}` : formatINR(amount);
}

/** One row of a rendered §15.5 statement, flattened from sections for a single table. */
export type StatementRowView =
  | { kind: "section"; key: string; label: string }
  | { kind: "row"; key: string; label: string; code: string; accountId: string | null; amounts: readonly string[] }
  | { kind: "subtotal" | "total"; key: string; label: string; amounts: readonly string[] };

export function statementRows(statement: FinancialStatement): StatementRowView[] {
  const rows: StatementRowView[] = [];
  for (const section of statement.sections) {
    rows.push({ kind: "section", key: section.key, label: section.label });
    for (const row of section.rows) {
      rows.push({ kind: "row", key: `${section.key}.${row.key}`, label: row.label, code: row.code, accountId: row.account_id, amounts: row.amounts });
    }
    rows.push({ kind: "subtotal", key: `${section.key}.total`, label: `Total ${section.label.toLowerCase()}`, amounts: section.total });
  }
  for (const total of statement.totals) {
    rows.push({ kind: "total", key: `totals.${total.key}`, label: total.label, amounts: total.amounts });
  }
  return rows;
}

export function totalAmounts(statement: FinancialStatement, key: string): readonly string[] {
  return statement.totals.find((t: StatementLine) => t.key === key)?.amounts ?? [];
}

/** Balance sheet check (§15.5): every column's assets − (equity + liabilities) is exactly zero. */
export function isBalanced(statement: FinancialStatement): boolean {
  return totalAmounts(statement, "difference").every((amount) => new Big(amount).eq(0));
}

const RATIO_SUFFIX: Record<Ratio["unit"], string> = { x: "×", pct: "%", inr: "" };

/** null → "—" (an undefined ratio is never shown as a number, §15.6). */
export function formatRatio(ratio: Pick<Ratio, "value" | "unit">): string {
  if (ratio.value === null) return "—";
  if (ratio.unit === "inr") return formatINR(ratio.value);
  return `${ratio.value}${RATIO_SUFFIX[ratio.unit]}`;
}

/** The current FY and the `count − 1` before it, newest first: [{value: "2026-27", …}]. */
export function fyOptions(today: string, count = 3): { value: string; label: string }[] {
  const start = fiscalYearStartYear(today);
  return Array.from({ length: count }, (_, i) => {
    const label = fiscalYearLabel(start - i);
    return { value: label, label: `FY ${label}` };
  });
}

// ---- queries --------------------------------------------------------------------------------

export interface AccountFilters {
  q?: string;
  group?: LedgerGroup | "";
  cursor?: string | null;
}

export function useLedgerAccounts(filters: AccountFilters) {
  return useQuery({
    queryKey: [LEDGER_KEY, "accounts", filters],
    queryFn: () =>
      api<Paginated<LedgerAccount>>(`/api/ledger/accounts/${buildQuery({ q: filters.q, group: filters.group, cursor: filters.cursor ?? undefined })}`),
    placeholderData: keepPreviousData,
  });
}

export function useAccountStatement(id: string, range: { from: string; to: string }) {
  return useQuery({
    queryKey: [LEDGER_KEY, "statement", id, range],
    queryFn: () => api<AccountStatement>(`/api/ledger/accounts/${id}/statement/${buildQuery(range)}`),
    placeholderData: keepPreviousData,
  });
}

export function useTrialBalance(asOf: string) {
  return useQuery({
    queryKey: [LEDGER_KEY, "trial-balance", asOf],
    queryFn: () => api<TrialBalance>(`/api/ledger/trial-balance${buildQuery({ as_of: asOf })}`),
    staleTime: STATEMENT_STALE_MS,
  });
}

export type StatementName = "pnl-statement" | "balance-sheet" | "cash-flow";

export interface StatementParams {
  fy?: string;
  month?: string;
  as_of?: string;
}

export function useFinancialStatement(name: StatementName, params: StatementParams, enabled = true) {
  return useQuery({
    queryKey: [LEDGER_KEY, name, params],
    queryFn: () => api<FinancialStatement>(`/api/reports/${name}${buildQuery({ ...params })}`),
    staleTime: STATEMENT_STALE_MS,
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useRatios(asOf: string, enabled = true) {
  return useQuery({
    queryKey: [LEDGER_KEY, "ratios", asOf],
    queryFn: () => api<Ratios>(`/api/reports/ratios${buildQuery({ as_of: asOf })}`),
    staleTime: STATEMENT_STALE_MS,
    enabled,
  });
}

export function useImportOpeningBalances() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: { fy: string; file: File }) => {
      const form = new FormData();
      form.append("fy", input.fy);
      form.append("file", input.file);
      return api<OpeningBalanceResult>("/api/ledger/opening-balances", { method: "POST", body: form });
    },
    onSuccess: () => client.invalidateQueries({ queryKey: [LEDGER_KEY] }),
  });
}
