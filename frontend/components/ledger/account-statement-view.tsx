"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { BasisBadge } from "@/components/primitives/basis-badge";
import { MoneyText } from "@/components/primitives/money-text";
import { PageHeader } from "@/components/primitives/page-header";
import { QueryState } from "@/components/primitives/query-state";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ICON_STROKE } from "@/lib/constants";
import { formatDrCr, groupLabel, useAccountStatement } from "@/lib/ledger";
import { fiscalYearBounds, fiscalYearStartYear, todayIso } from "@/lib/periods";

interface AccountStatementViewProps {
  id: string;
  today?: string;
}

/** One ledger's lines in a date range with a running Dr/Cr balance (§15.5). */
export function AccountStatementView({ id, today }: AccountStatementViewProps) {
  const now = today ?? todayIso();
  const [range, setRange] = useState({ from: fiscalYearBounds(fiscalYearStartYear(now)).from, to: now });
  const query = useAccountStatement(id, range);
  const data = query.data;

  return (
    <div className="space-y-5">
      <Link href="/reports/ledgers" className="nav-link inline-flex items-center gap-1 text-sm text-muted hover:text-foreground">
        <ArrowLeft size={16} strokeWidth={ICON_STROKE} aria-hidden /> All ledgers
      </Link>
      <PageHeader
        title={data ? data.account.name : "Ledger"}
        emphasis="statement"
        description={data ? `${data.account.code} · ${groupLabel(data.account.group)}` : undefined}
        actions={
          <>
            <Input aria-label="From" type="date" className="w-40" value={range.from} max={range.to} onChange={(event) => event.target.value && setRange({ ...range, from: event.target.value })} />
            <Input aria-label="To" type="date" className="w-40" value={range.to} min={range.from} onChange={(event) => event.target.value && setRange({ ...range, to: event.target.value })} />
          </>
        }
      />
      <QueryState isPending={query.isPending} error={query.error} onRetry={() => void query.refetch()} skeletonClassName="h-80 w-full">
        {data && (
          <div className="space-y-3">
            <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
              {data.meta.period.from} → {data.meta.period.to}
              <BasisBadge basis="accrual" pendingCount={data.meta.pending_count} />
            </p>
            <section aria-label="Ledger statement" className="rounded-card border border-border bg-surface">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Narration</TableHead>
                    <TableHead>Source</TableHead>
                    <TableHead className="text-right">Debit</TableHead>
                    <TableHead className="text-right">Credit</TableHead>
                    <TableHead className="text-right">Balance</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  <TableRow className="text-muted">
                    <TableCell colSpan={5}>Opening balance</TableCell>
                    <TableCell className="whitespace-nowrap text-right tabular-nums">{formatDrCr(data.opening_balance)}</TableCell>
                  </TableRow>
                  {data.lines.map((line) => (
                    <TableRow key={line.id}>
                      <TableCell className="whitespace-nowrap tabular-nums">{line.date}</TableCell>
                      <TableCell>{line.narration}</TableCell>
                      <TableCell className="text-muted">
                        {line.source_type}
                        {line.kind === "reversal" && " · reversal"}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{line.debit !== "0.00" && <MoneyText value={line.debit} />}</TableCell>
                      <TableCell className="text-right tabular-nums">{line.credit !== "0.00" && <MoneyText value={line.credit} />}</TableCell>
                      <TableCell className="whitespace-nowrap text-right tabular-nums">{formatDrCr(line.balance)}</TableCell>
                    </TableRow>
                  ))}
                  <TableRow className="font-semibold">
                    <TableCell colSpan={3}>Closing balance</TableCell>
                    <TableCell className="text-right tabular-nums">
                      <MoneyText value={data.totals.debit} />
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      <MoneyText value={data.totals.credit} />
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-right tabular-nums">{formatDrCr(data.closing_balance)}</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </section>
          </div>
        )}
      </QueryState>
    </div>
  );
}
