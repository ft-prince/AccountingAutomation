"use client";

import { NotebookTabs, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { CursorPager } from "@/components/primitives/cursor-pager";
import { EmptyState } from "@/components/primitives/empty-state";
import { NativeSelect } from "@/components/primitives/native-select";
import { PageHeader } from "@/components/primitives/page-header";
import { QueryState } from "@/components/primitives/query-state";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ICON_STROKE } from "@/lib/constants";
import { LEDGER_GROUPS, formatDrCr, groupLabel, useLedgerAccounts } from "@/lib/ledger";
import type { LedgerGroup } from "@/lib/types";

const SEARCH_DEBOUNCE_MS = 300;

/** §15.3 — every ledger, seeded and automatic (customers, vendors, expense categories, banks). */
export function LedgersView() {
  const [text, setText] = useState("");
  const [q, setQ] = useState("");
  const [group, setGroup] = useState<LedgerGroup | "">("");
  const [cursor, setCursor] = useState<string | null>(null);
  const accounts = useLedgerAccounts({ q, group, cursor });

  useEffect(() => {
    const handle = setTimeout(() => {
      setQ(text.trim());
      setCursor(null);
    }, SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(handle);
  }, [text]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="General"
        emphasis="ledgers"
        description="Created automatically the first time a customer, vendor, expense category or bank account is posted to. Balances are all-time, Dr/Cr."
      />
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[10rem] flex-1">
          <Search size={16} strokeWidth={ICON_STROKE} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
          <Input aria-label="Search ledgers" placeholder="Name or code…" className="pl-9" value={text} onChange={(event) => setText(event.target.value)} />
        </div>
        <NativeSelect
          aria-label="Group"
          value={group}
          onChange={(event) => {
            setGroup(event.target.value as LedgerGroup | "");
            setCursor(null);
          }}
        >
          <option value="">All groups</option>
          {LEDGER_GROUPS.map((g) => (
            <option key={g.value} value={g.value}>
              {g.label}
            </option>
          ))}
        </NativeSelect>
      </div>
      <QueryState isPending={accounts.isPending} error={accounts.error} onRetry={() => void accounts.refetch()} skeletonClassName="h-80 w-full">
        {accounts.data && accounts.data.results.length === 0 ? (
          <EmptyState icon={NotebookTabs} title="No ledgers match" description="Try another name, code or group." />
        ) : (
          <div className="rounded-card border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Ledger</TableHead>
                  <TableHead>Group</TableHead>
                  <TableHead className="text-right">Balance</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {accounts.data?.results.map((account) => (
                  <TableRow key={account.id}>
                    <TableCell className="font-mono text-xs">{account.code}</TableCell>
                    <TableCell>
                      <Link href={`/reports/ledgers/${account.id}`} className="font-medium hover:text-accent">
                        {account.name}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted">{groupLabel(account.group)}</TableCell>
                    <TableCell className="whitespace-nowrap text-right tabular-nums">{formatDrCr(account.balance)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <div className="border-t border-border px-4 py-2">
              <CursorPager next={accounts.data?.next} previous={accounts.data?.previous} onCursor={setCursor} isFetching={accounts.isFetching} count={accounts.data?.results.length} />
            </div>
          </div>
        )}
      </QueryState>
    </div>
  );
}
