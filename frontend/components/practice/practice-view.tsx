"use client";

import { Briefcase, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { EmptyState } from "@/components/primitives/empty-state";
import { PageHeader } from "@/components/primitives/page-header";
import { QueryState } from "@/components/primitives/query-state";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useSwitchOrg, useUser } from "@/lib/auth";
import { ICON_STROKE } from "@/lib/constants";
import { formatDate } from "@/lib/format";
import { formatINR } from "@/lib/money";
import { useClients } from "@/lib/practice";
import { canRunPractice } from "@/lib/roles";
import { ROUTES } from "@/lib/routes";
import { toastApiError } from "@/lib/toast";
import type { ClientRow } from "@/lib/types";
import { AddClientDialog } from "./add-client-dialog";

function NextDue({ due }: { due: ClientRow["next_gst_due"] }) {
  if (!due) return <span className="text-muted">No GSTIN</span>;
  return (
    <span>
      {due.return} <span className="text-muted">· {formatDate(due.due)}</span>
    </span>
  );
}

function Actions({ row }: { row: ClientRow }) {
  if (row.open_action_items === 0) return <span className="text-muted">—</span>;
  return (
    <span>
      {row.open_action_items}
      {row.overdue_action_items > 0 && <span className="text-danger"> · {row.overdue_action_items} overdue</span>}
    </span>
  );
}

/** §16.3 — one row per client org; clicking a row switches org and opens its dashboard. */
export function PracticeView() {
  const router = useRouter();
  const { data: me } = useUser();
  const clients = useClients();
  const switchOrg = useSwitchOrg();
  const [isAdding, setIsAdding] = useState(false);

  const open = (row: ClientRow) => {
    const go = () => router.push(ROUTES.dashboard);
    if (row.id === me?.org?.id) return go();
    switchOrg.mutate(row.id, { onSuccess: go, onError: (error) => toastApiError(error, "Could not switch client") });
  };

  const addButton = me && canRunPractice(me) && (
    <Button onClick={() => setIsAdding(true)}>
      <Plus size={16} strokeWidth={ICON_STROKE} aria-hidden /> Add client
    </Button>
  );

  return (
    <div className="space-y-6">
      <PageHeader title="Your" emphasis="clients" description="Every organisation you keep the books for, at a glance." actions={addButton} />
      <QueryState isPending={clients.isPending} error={clients.error} onRetry={() => void clients.refetch()}>
        {clients.data?.length === 0 ? (
          <EmptyState icon={Briefcase} title="No clients yet" description="Add a client to start collecting their invoices." action={addButton} />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Client</TableHead>
                <TableHead className="text-right">Awaiting review</TableHead>
                <TableHead className="text-right">Receivables</TableHead>
                <TableHead className="text-right">Payables</TableHead>
                <TableHead>Next GST due</TableHead>
                <TableHead>Open actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {clients.data?.map((row) => (
                <TableRow key={row.id} className="cursor-pointer" onClick={() => open(row)}>
                  <TableCell>
                    <button type="button" className="text-left font-medium hover:text-accent" disabled={switchOrg.isPending} onClick={(event) => { event.stopPropagation(); open(row); }}>
                      {row.name}
                    </button>
                    <div className="text-xs text-muted">{row.gstins.length > 0 ? row.gstins.join(" · ") : row.role}</div>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{row.invoices_awaiting_review}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatINR(row.receivables)}</TableCell>
                  <TableCell className="text-right tabular-nums">{formatINR(row.payables)}</TableCell>
                  <TableCell className="tabular-nums">
                    <NextDue due={row.next_gst_due} />
                  </TableCell>
                  <TableCell className="tabular-nums">
                    <Actions row={row} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </QueryState>
      <AddClientDialog open={isAdding} onOpenChange={setIsAdding} />
    </div>
  );
}
