import type { Metadata } from "next";
import { LedgersView } from "@/components/ledger/ledgers-view";

export const metadata: Metadata = { title: "Ledgers · Nexren Finance" };

export default function LedgersPage() {
  return <LedgersView />;
}
