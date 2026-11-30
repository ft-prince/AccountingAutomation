"use client";

import { AlertTriangle, CheckCircle2, Upload } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { BasisBadge } from "@/components/primitives/basis-badge";
import { NativeSelect } from "@/components/primitives/native-select";
import { PageHeader } from "@/components/primitives/page-header";
import { QueryState } from "@/components/primitives/query-state";
import { Tabs } from "@/components/primitives/tabs";
import { MoneyText } from "@/components/primitives/money-text";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { toast } from "@/hooks/use-toast";
import { ICON_STROKE } from "@/lib/constants";
import {
  formatRatio,
  fyOptions,
  groupLabel,
  isBalanced,
  useFinancialStatement,
  useImportOpeningBalances,
  useRatios,
  useTrialBalance,
  type StatementName,
} from "@/lib/ledger";
import { todayIso } from "@/lib/periods";
import { toastApiError } from "@/lib/toast";
import type { FinancialStatement } from "@/lib/types";
import { StatementTable } from "./statement-table";

type StatementTab = "trial-balance" | StatementName | "ratios";

const TABS: readonly { value: StatementTab; label: string }[] = [
  { value: "trial-balance", label: "Trial balance" },
  { value: "pnl-statement", label: "P&L" },
  { value: "balance-sheet", label: "Balance sheet" },
  { value: "cash-flow", label: "Cash flow" },
  { value: "ratios", label: "Ratios" },
];

const TITLES: Record<StatementName, string> = {
  "pnl-statement": "Profit and loss",
  "balance-sheet": "Balance sheet (month-ends)",
  "cash-flow": "Cash flow (indirect)",
};

/** §15.5 / §15.6 — automated statements from the general ledger. Pending CA sign-off. */
export function StatementsView({ today }: { today?: string }) {
  const now = today ?? todayIso();
  const fys = fyOptions(now);
  const [tab, setTab] = useState<StatementTab>("pnl-statement");
  const [fy, setFy] = useState(fys[0].value);
  const [asOf, setAsOf] = useState(now);
  const isStatement = tab === "pnl-statement" || tab === "balance-sheet" || tab === "cash-flow";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial"
        emphasis="statements"
        description="Derived from the general ledger: confirmed invoices, payments and opening balances. Accrual basis · pending CA sign-off."
        actions={
          isStatement ? (
            <NativeSelect aria-label="Financial year" value={fy} onChange={(event) => setFy(event.target.value)}>
              {fys.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </NativeSelect>
          ) : (
            <Input aria-label="As of" type="date" className="w-44" value={asOf} max={now} onChange={(event) => setAsOf(event.target.value || now)} />
          )
        }
      />
      <Tabs items={TABS} value={tab} onChange={setTab} ariaLabel="Statement" />
      {tab === "trial-balance" && <TrialBalancePanel asOf={asOf} />}
      {isStatement && <StatementPanel name={tab} fy={fy} />}
      {tab === "ratios" && <RatiosPanel asOf={asOf} />}
      <OpeningBalancesCard fys={fys} />
    </div>
  );
}

function MetaLine({ meta, extra }: { meta: FinancialStatement["meta"]; extra?: ReactNode }) {
  return (
    <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
      FY {meta.fy} · {meta.period.from} → {meta.period.to}
      <BasisBadge basis="accrual" pendingCount={meta.pending_count} />
      <span className="tabular-nums">{meta.invoice_count} confirmed invoices</span>
      {extra}
    </p>
  );
}

function StatementPanel({ name, fy }: { name: StatementName; fy: string }) {
  const query = useFinancialStatement(name, { fy });
  const data = query.data;
  const balanced = data && name === "balance-sheet" ? isBalanced(data) : null;
  return (
    <QueryState isPending={query.isPending} error={query.error} onRetry={() => void query.refetch()} skeletonClassName="h-96 w-full">
      {data && (
        <div className="space-y-3">
          <MetaLine
            meta={data.meta}
            extra={
              balanced === null ? null : balanced ? (
                <Badge variant="outline" className="gap-1 text-success">
                  <CheckCircle2 size={14} strokeWidth={ICON_STROKE} aria-hidden /> Balanced
                </Badge>
              ) : (
                <Badge variant="outline" className="gap-1 text-danger">
                  <AlertTriangle size={14} strokeWidth={ICON_STROKE} aria-hidden /> Does not balance
                </Badge>
              )
            }
          />
          <StatementTable statement={data} title={TITLES[name]} />
        </div>
      )}
    </QueryState>
  );
}

function TrialBalancePanel({ asOf }: { asOf: string }) {
  const query = useTrialBalance(asOf);
  const data = query.data;
  return (
    <QueryState isPending={query.isPending} error={query.error} onRetry={() => void query.refetch()} skeletonClassName="h-96 w-full">
      {data && (
        <div className="space-y-3">
          <MetaLine meta={data.meta} />
          <section aria-label="Trial balance" className="rounded-card border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Account</TableHead>
                  <TableHead>Group</TableHead>
                  <TableHead className="text-right">Debit</TableHead>
                  <TableHead className="text-right">Credit</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.rows.map((row) => (
                  <TableRow key={row.account_id}>
                    <TableCell className="font-mono text-xs">{row.code}</TableCell>
                    <TableCell>
                      <Link href={`/reports/ledgers/${row.account_id}`} className="hover:text-accent">
                        {row.name}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted">{groupLabel(row.group)}</TableCell>
                    <TableCell className="text-right tabular-nums">{row.debit !== "0.00" && <MoneyText value={row.debit} />}</TableCell>
                    <TableCell className="text-right tabular-nums">{row.credit !== "0.00" && <MoneyText value={row.credit} />}</TableCell>
                  </TableRow>
                ))}
                <TableRow className="font-semibold">
                  <TableCell colSpan={3}>Total</TableCell>
                  <TableCell className="text-right tabular-nums">
                    <MoneyText value={data.totals.debit} />
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    <MoneyText value={data.totals.credit} />
                  </TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </section>
        </div>
      )}
    </QueryState>
  );
}

function RatiosPanel({ asOf }: { asOf: string }) {
  const query = useRatios(asOf);
  const data = query.data;
  return (
    <QueryState isPending={query.isPending} error={query.error} onRetry={() => void query.refetch()} skeletonClassName="h-64 w-full">
      {data && (
        <div className="space-y-3">
          <MetaLine meta={data.meta} />
          <section aria-label="Ratios" className="rounded-card border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Measure</TableHead>
                  <TableHead className="text-right">Value</TableHead>
                  <TableHead>How it is computed</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.ratios.map((ratio) => (
                  <TableRow key={ratio.key}>
                    <TableCell className="font-medium">{ratio.label}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatRatio(ratio)}</TableCell>
                    <TableCell className="text-muted">{ratio.formula}</TableCell>
                  </TableRow>
                ))}
                <TableRow>
                  <TableCell className="font-medium">DSO / DPO</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {data.dso_days ?? "—"} / {data.dpo_days ?? "—"} days
                  </TableCell>
                  <TableCell className="text-muted">invoice-based, trailing 90 days (§7.2)</TableCell>
                </TableRow>
              </TableBody>
            </Table>
          </section>
        </div>
      )}
    </QueryState>
  );
}

function OpeningBalancesCard({ fys }: { fys: { value: string; label: string }[] }) {
  const [fy, setFy] = useState(fys[0].value);
  const [file, setFile] = useState<File | null>(null);
  const mutation = useImportOpeningBalances();
  const upload = () => {
    if (!file) return;
    mutation.mutate(
      { fy, file },
      {
        onSuccess: (result) =>
          toast({ title: result.changed ? `Opening balances posted for FY ${fy}` : "Opening balances unchanged" }),
        onError: (error) => toastApiError(error, "Opening balances not imported"),
      },
    );
  };
  return (
    <section aria-label="Opening balances" className="space-y-3 rounded-card border border-border bg-surface p-4">
      <div>
        <h2 className="text-sm font-semibold">Opening balances</h2>
        <p className="text-sm text-muted">
          CSV with columns <span className="font-mono">account,debit,credit</span> (account = code or exact name). Debits must equal credits;
          balance-sheet accounts only. Re-importing replaces the previous import for that FY.
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <NativeSelect aria-label="Opening balances FY" value={fy} onChange={(event) => setFy(event.target.value)}>
          {fys.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <Input aria-label="Opening balances CSV" type="file" accept=".csv,text/csv" className="w-72" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
        <Button onClick={upload} disabled={!file || mutation.isPending}>
          <Upload size={16} strokeWidth={ICON_STROKE} aria-hidden /> Import
        </Button>
      </div>
    </section>
  );
}
