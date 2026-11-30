import type { Metadata } from "next";
import { StatementsView } from "@/components/ledger/statements-view";

export const metadata: Metadata = { title: "Financial statements · Nexren Finance" };

export default function StatementsPage() {
  return <StatementsView />;
}
