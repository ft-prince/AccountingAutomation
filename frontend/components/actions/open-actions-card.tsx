"use client";

import Link from "next/link";
import { QueryState } from "@/components/primitives/query-state";
import { formatDate, humanize } from "@/lib/format";
import { useActionItems } from "@/lib/practice";

const DASHBOARD_LIMIT = 5;

/** Dashboard tile (§16.2): open action items, shown to every role. */
export function OpenActionsCard() {
  const items = useActionItems("open");
  const open = items.data ?? [];
  return (
    <section aria-label="Open action items" className="space-y-3 rounded-card border border-border bg-surface p-4">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Open action items</h2>
        <Link href="/actions" className="text-sm text-muted hover:text-foreground">
          View all
        </Link>
      </div>
      <QueryState isPending={items.isPending} error={items.error} onRetry={() => void items.refetch()} skeletonClassName="h-16 w-full">
        {open.length === 0 ? (
          <p className="text-sm text-muted">Nothing open — you are all caught up.</p>
        ) : (
          <ul className="divide-y divide-border">
            {open.slice(0, DASHBOARD_LIMIT).map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                <span className="truncate">{item.title}</span>
                <span className={`shrink-0 text-xs tabular-nums ${item.is_overdue ? "text-danger" : "text-muted"}`}>
                  {item.due_date ? `due ${formatDate(item.due_date)}` : humanize(item.kind)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </QueryState>
    </section>
  );
}
