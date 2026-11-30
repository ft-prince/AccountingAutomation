import type { Metadata } from "next";
import { AccountStatementView } from "@/components/ledger/account-statement-view";

export const metadata: Metadata = { title: "Ledger statement · Nexren Finance" };

export default async function LedgerStatementPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <AccountStatementView id={id} />;
}
