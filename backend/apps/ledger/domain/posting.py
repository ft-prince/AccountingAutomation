"""Source event → balanced journal lines. PROJECT_SPECS §15.4 (G1–G8). Pure: no Django, no I/O.

Ledgers are named by `Ref`; the service layer resolves a Ref to an Account row (get-or-create for
party, category and bank ledgers, §15.3)."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from apps.ledger.domain.chart import PNL_NATURES, Nature

ZERO = Decimal("0")
HEADS = ("cgst", "sgst", "igst", "cess")


class PostingError(ValueError):
    pass


class UnbalancedEntryError(PostingError):
    """G8: Σ Dr ≠ Σ Cr. `difference` = Σ Dr − Σ Cr."""

    def __init__(self, difference: Decimal) -> None:
        self.difference = difference
        side = "debits exceed credits" if difference > 0 else "credits exceed debits"
        super().__init__(f"Entry does not balance: {side} by {abs(difference):.2f}")


@dataclass(frozen=True, order=True)
class Ref:
    kind: str  # system | receivable | payable | category | bank | account (resolved pk)
    id: str


def system(key: str) -> Ref:
    return Ref("system", key)


def receivable(party_id: str) -> Ref:
    return Ref("receivable", party_id)


def payable(party_id: str) -> Ref:
    return Ref("payable", party_id)


def category(category_id: str) -> Ref:
    return Ref("category", category_id)


def bank(bank_account_id: str) -> Ref:
    return Ref("bank", bank_account_id)


@dataclass(frozen=True)
class Posting:
    ref: Ref
    debit: Decimal
    credit: Decimal


@dataclass(frozen=True)
class TaxHeads:
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    cess: Decimal

    @property
    def total(self) -> Decimal:
        return self.cgst + self.sgst + self.igst + self.cess

    def by_head(self) -> tuple[tuple[str, Decimal], ...]:
        return tuple((h, getattr(self, h)) for h in HEADS)


@dataclass(frozen=True)
class InvoiceLineFacts:
    taxable: Decimal
    heads: TaxHeads
    category_id: str | None
    category_itc_eligible: bool  # True when the line has no category


@dataclass(frozen=True)
class InvoiceFacts:
    direction: str  # inward | outward
    party_id: str
    is_reverse_charge: bool
    itc_eligible: bool
    total: Decimal
    round_off: Decimal
    lines: tuple[InvoiceLineFacts, ...]

    @property
    def tax(self) -> Decimal:
        return sum((ln.heads.total for ln in self.lines), ZERO)


Signed = tuple[Ref, Decimal]  # positive = debit, negative = credit


def consolidate(amounts: Iterable[Signed]) -> tuple[Posting, ...]:
    """Net each ledger to one side, drop zeros, and refuse an unbalanced result (G8)."""
    net: dict[Ref, Decimal] = {}
    for ref, amount in amounts:
        net[ref] = net.get(ref, ZERO) + amount
    difference = sum(net.values(), ZERO)
    if difference != 0:
        raise UnbalancedEntryError(difference)
    return tuple(
        Posting(ref, max(v, ZERO), max(-v, ZERO)) for ref, v in sorted(net.items()) if v != 0
    )


def reverse(postings: Sequence[Posting]) -> tuple[Posting, ...]:
    """G7: a reversal swaps every Dr and Cr."""
    return tuple(Posting(p.ref, p.credit, p.debit) for p in postings)


def invoice_postings(inv: InvoiceFacts) -> tuple[Posting, ...]:
    if inv.direction == "outward":
        return consolidate(_outward(inv))
    if inv.direction == "inward":
        return consolidate(_inward(inv))
    raise PostingError(f"Unknown invoice direction {inv.direction!r}")


def _party_amount(inv: InvoiceFacts) -> Decimal:
    """Under reverse charge the supplier does not collect the tax (§3.6, §15.9 Q1/Q2)."""
    return inv.total - inv.tax if inv.is_reverse_charge else inv.total


def _outward(inv: InvoiceFacts) -> list[Signed]:
    """G1."""
    out: list[Signed] = [
        (receivable(inv.party_id), _party_amount(inv)),
        (system("round_off"), -inv.round_off),
    ]
    for ln in inv.lines:
        out.append((system("sales"), -ln.taxable))
        if not inv.is_reverse_charge:
            out += [(system(f"output_{h}"), -v) for h, v in ln.heads.by_head()]
    return out


def _inward(inv: InvoiceFacts) -> list[Signed]:
    """G2: ITC claimable per line; blocked tax is capitalised into the expense (§3.7)."""
    out: list[Signed] = [
        (payable(inv.party_id), -_party_amount(inv)),
        (system("round_off"), inv.round_off),
    ]
    for ln in inv.lines:
        expense = category(ln.category_id) if ln.category_id else system("uncategorised")
        claimable = inv.itc_eligible and ln.category_itc_eligible
        out.append((expense, ln.taxable if claimable else ln.taxable + ln.heads.total))
        if claimable:
            out += [(system(f"input_{h}"), v) for h, v in ln.heads.by_head()]
        if inv.is_reverse_charge:
            out += [(system(f"output_{h}"), -v) for h, v in ln.heads.by_head()]
    return out


def cash_ledger(bank_account_id: str | None, method: str) -> Ref:
    """G4: the matched bank's ledger, else Cash for cash payments, else Bank — Unassigned."""
    if bank_account_id:
        return bank(bank_account_id)
    return system("cash") if method == "cash" else system("bank_unassigned")


def payment_postings(
    direction: str, amount: Decimal, party_id: str | None, cash: Ref
) -> tuple[Posting, ...]:
    """G3 / G4. Allocations post nothing (G5)."""
    if direction == "received":
        party = receivable(party_id) if party_id else system("sundry_debtors")
        return consolidate([(cash, amount), (party, -amount)])
    if direction == "made":
        party = payable(party_id) if party_id else system("sundry_creditors")
        return consolidate([(party, amount), (cash, -amount)])
    raise PostingError(f"Unknown payment direction {direction!r}")


@dataclass(frozen=True)
class OpeningRow:
    line_no: int
    ref: Ref
    nature: Nature
    debit: Decimal
    credit: Decimal
    label: str = ""


def opening_postings(rows: Sequence[OpeningRow]) -> tuple[Posting, ...]:
    """G6: balance-sheet accounts only, one side per row, Σ Dr = Σ Cr."""
    errors = [msg for row in rows if (msg := _opening_row_error(row))]
    if errors:
        raise PostingError("; ".join(errors))
    return consolidate((row.ref, row.debit - row.credit) for row in rows)


def _opening_row_error(row: OpeningRow) -> str | None:
    where = f"row {row.line_no}"
    if row.nature in PNL_NATURES:
        return (
            f"{where}: {row.label} is {row.nature} — opening balances take asset, "
            "liability or equity accounts only"
        )
    if row.debit < 0 or row.credit < 0:
        return f"{where}: negative amount"
    if row.debit > 0 and row.credit > 0:
        return f"{where}: both debit and credit"
    return None
