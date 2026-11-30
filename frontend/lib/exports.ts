"use client";

// PROJECT_SPECS §10 Exports — GET /api/exports/{gstr1|gstr3b|csv}. Plain download links; the browser
// follows them with the session cookie, so no fetch wrapper is needed. The GSTR-1 pre-filing check
// is JSON and goes through the api() wrapper.
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { buildQuery } from "@/lib/query";
import type { Gstr1Precheck } from "@/lib/types";

export const CSV_EXPORT_TYPES = ["tally", "zoho", "raw"] as const;
export type CsvExportType = (typeof CSV_EXPORT_TYPES)[number];

const MONTH_PATTERN = /^(\d{4})-(\d{2})-\d{2}$/;

/** "2026-08-15" → "082026", the MMYYYY form the GST portal and the export API use. */
export function toGstPeriod(isoDate: string): string {
  const match = MONTH_PATTERN.exec(isoDate);
  if (!match) throw new Error(`Expected YYYY-MM-DD, got "${isoDate}"`);
  return `${match[2]}${match[1]}`;
}

export function gstr1ExportUrl(period: string): string {
  return `/api/exports/gstr1${buildQuery({ period })}`;
}

export function gstr1PrecheckUrl(period: string): string {
  return `/api/exports/gstr1/precheck${buildQuery({ period })}`;
}

/** §3.2 heads vs place of supply for the period. Errors mean the server will refuse the GSTR-1 export (409). */
export function useGstr1Precheck(period: string | null) {
  return useQuery({
    queryKey: ["exports", "gstr1-precheck", period],
    queryFn: () => api<Gstr1Precheck>(gstr1PrecheckUrl(period ?? "")),
    enabled: period !== null,
  });
}

export function gstr3bExportUrl(period: string): string {
  return `/api/exports/gstr3b${buildQuery({ period })}`;
}

export function csvExportUrl(type: CsvExportType, range?: { from: string; to: string }): string {
  return `/api/exports/csv${buildQuery({ type, from: range?.from, to: range?.to })}`;
}
