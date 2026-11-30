import Big from "big.js";
import { RenataLogo } from "@/components/shell/brand-mark";
import { formatDateNumeric } from "@/lib/format";
import { amountInWords, formatINR, orZero } from "@/lib/money";
import type { InvoiceDetail, InvoiceLine } from "@/lib/types";
import { cn } from "@/lib/utils";

type Block = InvoiceDetail["letterhead"]["seller"];
type Row = [string, string | null | undefined];

const money = (value: string | null | undefined) => formatINR(orZero(value), { symbol: false });
const isIntra = (invoice: InvoiceDetail) => invoice.supply_type === "intra";

// §9 invoice paper: one rule colour and one band colour everywhere on the sheet.
const RULE = "border-doc-line";
const CELL = `border ${RULE} px-2 py-1.5`;
const BAND = `border-b ${RULE} bg-doc-band px-3 py-1`;

function SellerBlock({ seller }: { seller: Block }) {
  const lines = [
    seller.gstin && `GSTIN ${seller.gstin}`,
    seller.phone,
    seller.email,
    seller.website,
    seller.udyam_no && `MSME/Udyam No ${seller.udyam_no}`,
  ].filter((line): line is string => Boolean(line));
  return (
    <div className="space-y-0.5 text-[11px] leading-snug">
      <p className="text-sm font-bold">{seller.name}</p>
      {seller.address && <p className="whitespace-pre-line">{seller.address}</p>}
      {lines.map((line) => (
        <p key={line}>{line}</p>
      ))}
    </div>
  );
}

function PartyBox({ title, party, className }: { title: string; party: Block; className?: string }) {
  return (
    <div className={className}>
      <p className={cn(BAND, "text-[11px] font-bold")}>{title}</p>
      <div className="space-y-0.5 px-3 py-2 text-[11px] leading-snug">
        <p className="font-bold uppercase">{party.name}</p>
        {party.address && <p className="whitespace-pre-line">{party.address}</p>}
        {party.state && <p>{party.state}</p>}
        {party.gstin && <p>GSTIN {party.gstin}</p>}
      </div>
    </div>
  );
}

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[7.5rem_1fr] text-[11px]">
      <span>{label}</span>
      <span className="font-bold tabular-nums">: {value}</span>
    </div>
  );
}

/** Per-head rate: intra splits the line rate equally between CGST and SGST (§3.2). */
function TaxCells({ line, intra }: { line: InvoiceLine; intra: boolean }) {
  const rate = new Big(orZero(line.rate));
  const heads: [Big, string | null | undefined][] = intra ? [[rate.div(2), line.cgst], [rate.div(2), line.sgst]] : [[rate, line.igst]];
  return heads.flatMap(([headRate, amount], index) => [
    <td key={`r${index}`} className={cn(CELL, "text-right")}>{headRate.toString()}%</td>,
    <td key={`a${index}`} className={cn(CELL, "text-right")}>{money(amount)}</td>,
  ]);
}

function LinesTable({ invoice }: { invoice: InvoiceDetail }) {
  const intra = isIntra(invoice);
  const headNames = intra ? ["CGST", "SGST"] : ["IGST"];
  return (
    <table className="w-full border-collapse text-[11px] tabular-nums">
      <thead className="bg-doc-band font-bold">
        <tr>
          <th rowSpan={2} className={cn(CELL, "w-8 text-left")}>#</th>
          <th rowSpan={2} className={cn(CELL, "text-left")}>Item &amp; Description</th>
          <th rowSpan={2} className={cn(CELL, "text-left")}>HSN/SAC</th>
          <th rowSpan={2} className={cn(CELL, "text-right")}>Qty</th>
          <th rowSpan={2} className={cn(CELL, "text-right")}>Rate</th>
          {headNames.map((head) => (
            <th key={head} colSpan={2} className={cn(CELL, "text-center")}>{head}</th>
          ))}
          <th rowSpan={2} className={cn(CELL, "text-right")}>Amount</th>
        </tr>
        <tr>
          {headNames.flatMap((head) => [
            <th key={`${head}%`} className={cn(CELL, "text-right")}>%</th>,
            <th key={`${head}amt`} className={cn(CELL, "text-right")}>Amt</th>,
          ])}
        </tr>
      </thead>
      <tbody>
        {invoice.lines.map((line) => (
          <tr key={line.id} className="align-top">
            <td className={CELL}>{line.line_no}</td>
            <td className={cn(CELL, "max-w-xs whitespace-pre-line")}>{line.description || "—"}</td>
            <td className={CELL}>{line.hsn_sac || "—"}</td>
            <td className={cn(CELL, "text-right")}>{line.quantity ? new Big(line.quantity).toString() : "—"} {line.uom}</td>
            <td className={cn(CELL, "text-right")}>{money(line.unit_price)}</td>
            <TaxCells line={line} intra={intra} />
            <td className={cn(CELL, "text-right")}>{money(line.taxable_value)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TotalRow({ label, value, isStrong = false }: { label: string; value: string; isStrong?: boolean }) {
  return (
    <div className={cn("flex justify-between gap-6 px-3 py-1 tabular-nums", isStrong && "font-bold")}>
      <span>{label}</span>
      <span>{value}</span>
    </div>
  );
}

function Totals({ invoice }: { invoice: InvoiceDetail }) {
  const heads: Row[] = isIntra(invoice) ? [["CGST", invoice.cgst], ["SGST", invoice.sgst]] : [["IGST", invoice.igst]];
  const optional = ([["Cess", invoice.cess], ["Round off", invoice.round_off]] as Row[]).filter(([, value]) => !new Big(orZero(value)).eq(0));
  return (
    <div className="py-2 text-[11px]">
      <TotalRow label="Sub Total" value={money(invoice.taxable_value)} />
      {[...heads, ...optional].map(([label, value]) => (
        <TotalRow key={label} label={label} value={money(value)} />
      ))}
      <TotalRow label="Total" value={formatINR(orZero(invoice.total))} isStrong />
    </div>
  );
}

/** §9 invoice paper: GST tax-invoice layout and look of the owner's Zoho reference. Logo only on our own sales. */
export function InvoiceDocument({ invoice }: { invoice: InvoiceDetail }) {
  const { seller, bill_to: billTo, ship_to: shipTo, place_of_supply: placeOfSupply, terms } = invoice.letterhead;
  const isSale = invoice.direction === "outward";
  return (
    <article aria-label="Invoice document" className={cn("mx-auto max-w-4xl border bg-white font-serif text-doc-ink", RULE)}>
      <header className={cn("flex items-end justify-between gap-6 border-b p-4", RULE)}>
        <div className="flex items-center gap-5">
          {isSale && <RenataLogo height={44} lightOnly />}
          <SellerBlock seller={seller} />
        </div>
        <h2 className="text-3xl font-normal">{isSale ? "Tax Invoice" : "Purchase Invoice"}</h2>
      </header>

      <div className={cn("grid grid-cols-2 border-b", RULE)}>
        <div className="space-y-0.5 px-3 py-2">
          <Meta label="#" value={invoice.invoice_number} />
          <Meta label="Invoice Date" value={formatDateNumeric(invoice.invoice_date)} />
          <Meta label="Due Date" value={formatDateNumeric(invoice.due_date)} />
          {invoice.payment_terms && <Meta label="Terms" value={invoice.payment_terms} />}
        </div>
        <div className={cn("border-l px-3 py-2", RULE)}>
          <Meta label="Place Of Supply" value={placeOfSupply || "—"} />
        </div>
      </div>

      <div className="grid grid-cols-2">
        <PartyBox title="Bill To" party={billTo} />
        <PartyBox title="Ship To" party={shipTo} className={cn("border-l", RULE)} />
      </div>

      <LinesTable invoice={invoice} />

      <div className="grid grid-cols-2">
        <div className="space-y-3 px-3 py-2 text-[11px]">
          <div>
            <p>Total In Words</p>
            <p className="font-bold">{amountInWords(orZero(invoice.total))}</p>
          </div>
          {invoice.notes && (
            <div>
              <p>Notes</p>
              <p className="whitespace-pre-line">{invoice.notes}</p>
            </div>
          )}
          {terms && (
            <div>
              <p>Terms &amp; Conditions</p>
              <p className="whitespace-pre-line">{terms}</p>
            </div>
          )}
        </div>
        <div className={cn("border-l", RULE)}>
          <Totals invoice={invoice} />
          <div className={cn("flex h-28 flex-col justify-between border-t px-3 py-2 text-center text-[11px]", RULE)}>
            <span>For {seller.name}</span>
            <span>Authorized Signature</span>
          </div>
        </div>
      </div>
    </article>
  );
}
