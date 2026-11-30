// PROJECT_SPECS §11 — frontend routes. Shared by the sidebar, middleware and placeholder pages.
export const ROUTES = { login: "/login", dashboard: "/dashboard" } as const;

export interface NavRoute {
  href: string;
  label: string;
}

export const APP_NAV: readonly NavRoute[] = [
  { href: "/practice", label: "Practice" },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/upload", label: "Upload" },
  { href: "/review", label: "Review" },
  { href: "/invoices", label: "Invoices" },
  { href: "/payments", label: "Payments" },
  { href: "/bank", label: "Bank" },
  { href: "/parties", label: "Parties" },
  { href: "/inbox", label: "Inbox" },
  { href: "/reports", label: "Reports" },
  { href: "/reports/statements", label: "Statements" },
  { href: "/reports/ledgers", label: "Ledgers" },
  { href: "/actions", label: "Actions" },
  { href: "/forecast", label: "Forecast" },
  { href: "/reconciliation", label: "Reconciliation" },
  { href: "/settings", label: "Settings" },
  { href: "/guide", label: "Guide" },
];

export const DEFAULT_BRAND_NAME = "Nexren Finance";

/** The nav entry a path belongs to: the longest matching href, so /reports/ledgers/x marks
 * "Ledgers" and not also "Reports". */
export function activeNavHref(pathname: string): string | undefined {
  return APP_NAV.filter((r) => pathname === r.href || pathname.startsWith(`${r.href}/`))
    .map((r) => r.href)
    .sort((a, b) => b.length - a.length)[0];
}
