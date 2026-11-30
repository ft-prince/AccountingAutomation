"use client";

import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import Link from "next/link";
import { errorMessage } from "@/components/primitives/query-state";
import { ICON_STROKE } from "@/lib/constants";
import type { useGstr1Precheck } from "@/lib/exports";
import type { PrecheckIssue } from "@/lib/types";

type PrecheckQuery = ReturnType<typeof useGstr1Precheck>;

/** True only when the check ran and found no blocking errors; the server refuses GSTR-1 otherwise (409). */
export function isGstr1Exportable(query: PrecheckQuery): boolean {
  return query.isSuccess && query.data.errors.length === 0;
}

function IssueList({ issues }: { issues: readonly PrecheckIssue[] }) {
  return (
    <ul className="mt-1 divide-y divide-border">
      {issues.map((issue) => (
        <li key={`${issue.invoice_id}-${issue.code}`} className="py-1.5 text-xs">
          <Link href={`/invoices/${issue.invoice_id}`} className="font-medium underline-offset-2 hover:text-accent hover:underline">
            {issue.invoice_number}
          </Link>
          <span className="text-muted"> · {issue.party} · </span>
          {issue.message}
        </li>
      ))}
    </ul>
  );
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** §3.2 pre-filing check result shown under the export buttons: blocking errors, then warnings. */
export function Gstr1PrecheckResult({ query }: { query: PrecheckQuery }) {
  if (query.isPending) return <p className="basis-full text-xs text-muted">Checking GSTR-1 tax heads…</p>;
  if (query.isError) {
    return (
      <p role="alert" className="flex basis-full items-start gap-2 text-xs text-danger">
        <XCircle size={14} strokeWidth={ICON_STROKE} className="mt-0.5 shrink-0" aria-hidden />
        GSTR-1 pre-filing check failed: {errorMessage(query.error)}
      </p>
    );
  }
  const { errors, warnings, invoice_count } = query.data;
  return (
    <div className="basis-full space-y-2">
      {errors.length > 0 && (
        <div role="alert" className="rounded-card border border-danger px-3 py-2">
          <p className="flex items-center gap-2 text-sm font-medium text-danger">
            <XCircle size={16} strokeWidth={ICON_STROKE} aria-hidden />
            {errors.length === 1 ? "1 invoice blocks" : `${errors.length} invoices block`} GSTR-1 — fix the tax heads or place of supply
          </p>
          <IssueList issues={errors} />
        </div>
      )}
      {warnings.length > 0 && (
        <div role="status" className="rounded-card border border-warning px-3 py-2">
          <p className="flex items-center gap-2 text-sm font-medium text-warning">
            <AlertTriangle size={16} strokeWidth={ICON_STROKE} aria-hidden />
            {plural(warnings.length, "warning")} to confirm (does not block export)
          </p>
          <IssueList issues={warnings} />
        </div>
      )}
      {errors.length === 0 && warnings.length === 0 && (
        <p className="flex items-center gap-2 text-xs text-muted">
          <CheckCircle2 size={14} strokeWidth={ICON_STROKE} className="text-success" aria-hidden />
          Pre-filing check passed · {plural(invoice_count, "invoice")}
        </p>
      )}
    </div>
  );
}
