// PROJECT_SPECS §12 / §16.1 role checks mirrored client-side for affordances only; the API is authoritative.
import type { NavRoute } from "@/lib/routes";
import type { MemberRole } from "@/lib/types";

type Role = string | null | undefined;

const CONFIRMING_ROLES: readonly string[] = ["owner", "accountant"];
const COMPLETING_ROLES: readonly string[] = ["owner", "client"];
const COMMENTING_ROLES: readonly string[] = ["owner", "accountant", "reviewer", "client"];
const CLIENT_NAV: readonly string[] = ["/dashboard", "/upload", "/reports", "/reports/statements", "/actions"];
const PRACTICE_HREF = "/practice";
const PRACTICE_MIN_ORGS = 2;

const hasRole = (allowed: readonly string[], role: Role): boolean => role !== null && role !== undefined && allowed.includes(role);

export function isOwner(role: Role): boolean {
  return role === "owner";
}

export function isClient(role: Role): boolean {
  return role === "client";
}

/** viewer cannot confirm invoices (§12); reviewer may review but not confirm. */
export function canConfirmInvoices(role: Role): boolean {
  return hasRole(CONFIRMING_ROLES, role);
}

/** §16.1 action items: CA roles create/edit; the client (or its owner) completes; viewers only read. */
export function canManageActions(role: Role): boolean {
  return hasRole(CONFIRMING_ROLES, role);
}

export function canCompleteActions(role: Role): boolean {
  return hasRole(COMPLETING_ROLES, role);
}

export function canCommentOnActions(role: Role): boolean {
  return hasRole(COMMENTING_ROLES, role);
}

interface Memberships {
  orgs: readonly { role: string }[];
}

/** POST /api/practice/clients needs an owner/accountant membership somewhere. */
export function canRunPractice(me: Memberships): boolean {
  return me.orgs.some((org) => hasRole(CONFIRMING_ROLES, org.role));
}

/** §11 nav: client → Dashboard, Upload, Reports, Statements, Actions only; Practice for ≥ 2 orgs or any CA membership. */
export function visibleNav(nav: readonly NavRoute[], me: (Memberships & { role: Role }) | undefined): NavRoute[] {
  if (!me) return [];
  if (isClient(me.role)) return nav.filter((route) => CLIENT_NAV.includes(route.href));
  const showPractice = me.orgs.length >= PRACTICE_MIN_ORGS || canRunPractice(me);
  return nav.filter((route) => route.href !== PRACTICE_HREF || showPractice);
}

/** §16.1: pages a client may open — exact paths, so /reports does not let /reports/ledgers through. */
const CLIENT_PAGES: readonly string[] = [...CLIENT_NAV, "/guide"];

export function clientCanOpen(pathname: string): boolean {
  return CLIENT_PAGES.includes(pathname.replace(/\/$/, "") || "/");
}

export const MEMBER_ROLES: readonly MemberRole[] = ["owner", "accountant", "reviewer", "viewer", "client"];
