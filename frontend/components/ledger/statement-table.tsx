import Link from "next/link";
import { MoneyText } from "@/components/primitives/money-text";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { statementRows } from "@/lib/ledger";
import type { FinancialStatement } from "@/lib/types";
import { cn } from "@/lib/utils";

interface StatementTableProps {
  statement: FinancialStatement;
  title: string;
}

/** §15.5 P&L, balance sheet or cash flow: one money column per period, tabular figures. Account
 * rows link to their ledger statement. */
export function StatementTable({ statement, title }: StatementTableProps) {
  const rows = statementRows(statement);
  return (
    <section aria-label={title} className="rounded-card border border-border bg-surface">
      <h2 className="border-b border-border px-4 py-3 text-sm font-semibold">{title}</h2>
      <div className="overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="min-w-[14rem]">Particulars</TableHead>
              {statement.columns.map((column) => (
                <TableHead key={column.key} className="whitespace-nowrap text-right">
                  {column.label}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) =>
              row.kind === "section" ? (
                <TableRow key={row.key}>
                  <TableCell colSpan={statement.columns.length + 1} className="pt-5 text-xs font-semibold uppercase tracking-wide text-muted">
                    {row.label}
                  </TableCell>
                </TableRow>
              ) : (
                <TableRow key={row.key} className={cn(row.kind !== "row" && "font-semibold", row.kind === "total" && "bg-background")}>
                  <TableCell className={cn(row.kind === "row" && "pl-8")}>
                    {row.kind === "row" && row.accountId ? (
                      <Link href={`/reports/ledgers/${row.accountId}`} className="hover:text-accent">
                        {row.label}
                      </Link>
                    ) : (
                      row.label
                    )}
                  </TableCell>
                  {row.amounts.map((amount, i) => (
                    <TableCell key={statement.columns[i]?.key ?? i} className="whitespace-nowrap text-right tabular-nums">
                      <MoneyText value={amount} />
                    </TableCell>
                  ))}
                </TableRow>
              ),
            )}
          </TableBody>
        </Table>
      </div>
    </section>
  );
}
