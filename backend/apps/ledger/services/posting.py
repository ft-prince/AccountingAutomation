"""Post, reverse and re-post source documents (§15.4 G1–G8). Callers own the transaction: the
invoice and payment services call these inside their own `transaction.atomic()`."""

from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Max, Q

from apps.accounts.models import Organization
from apps.invoices.models import Invoice, InvoiceStatus
from apps.ledger.domain.posting import (
    InvoiceFacts,
    InvoiceLineFacts,
    Posting,
    PostingError,
    Ref,
    TaxHeads,
    cash_ledger,
    invoice_postings,
    payment_postings,
    reverse,
)
from apps.ledger.models import EntryKind, JournalEntry, JournalLine, SourceType
from apps.ledger.services.chart import Resolver, ensure_chart
from apps.payments.models import BankTransaction, Payment

NARRATION_MAX = 300


def invoice_facts(invoice: Invoice) -> InvoiceFacts:
    lines = tuple(
        InvoiceLineFacts(
            taxable=ln.taxable_value,
            heads=TaxHeads(ln.cgst, ln.sgst, ln.igst, ln.cess),
            category_id=str(ln.category_id) if ln.category_id else None,
            category_itc_eligible=ln.category.itc_eligible if ln.category else True,
        )
        for ln in invoice.lines.select_related("category")
    )
    if not lines:  # §15.4 G1/G2: an invoice without lines posts from its header totals
        heads = TaxHeads(invoice.cgst, invoice.sgst, invoice.igst, invoice.cess)
        lines = (InvoiceLineFacts(invoice.taxable_value, heads, None, True),)
    return InvoiceFacts(
        direction=invoice.direction,
        party_id=str(invoice.party_id),
        is_reverse_charge=invoice.is_reverse_charge,
        itc_eligible=invoice.itc_eligible,
        total=invoice.total,
        round_off=invoice.round_off,
        lines=lines,
    )


def sync_invoice(invoice: Invoice) -> JournalEntry | None:
    """Confirmed → posted (G1/G2); anything else → no active entry (G7)."""
    postings = (
        invoice_postings(invoice_facts(invoice))
        if invoice.status == InvoiceStatus.CONFIRMED
        else ()
    )
    narration = f"{invoice.direction.title()} invoice {invoice.invoice_number} · {invoice.party}"
    return sync_source(
        invoice.org,
        SourceType.INVOICE,
        str(invoice.pk),
        invoice.invoice_date,
        narration,
        postings,
    )


def sync_payment(payment: Payment) -> JournalEntry | None:
    """G3/G4. The cash side follows the matched bank transaction, if any."""
    txn = BankTransaction.objects.filter(matched_payment=payment).only("bank_account_id").first()
    cash = cash_ledger(str(txn.bank_account_id) if txn else None, payment.method)
    party_id = str(payment.party_id) if payment.party_id else None
    postings = (
        payment_postings(payment.direction, payment.amount, party_id, cash)
        if payment.amount > 0
        else ()
    )
    who = f" · {payment.party}" if payment.party_id else ""
    narration = f"Payment {payment.direction} {payment.reference}{who}".strip()
    return sync_source(
        payment.org, SourceType.PAYMENT, str(payment.pk), payment.date, narration, postings
    )


def _active(org: Organization, source_type: str, source_id: str) -> JournalEntry | None:
    return (
        JournalEntry.objects.for_org(org)
        .filter(
            source_type=source_type,
            source_id=source_id,
            kind=EntryKind.POST,
            reversed_by__isnull=True,
        )
        .prefetch_related("lines")
        .first()
    )


def sync_source(
    org: Organization,
    source_type: str,
    source_id: str,
    on: date,
    narration: str,
    postings: tuple[Posting, ...],
) -> JournalEntry | None:
    """Make the ledger match `postings` for one source. Identical → no-op (idempotent); different
    → reverse the active entry (dated as it was) and post anew. Returns the new entry, if any."""
    with transaction.atomic():
        resolver = Resolver(org)
        desired = sorted((str(resolver.account(p.ref).pk), p.debit, p.credit) for p in postings)
        active = _active(org, source_type, source_id)
        if active is not None:
            current = sorted((str(ln.account_id), ln.debit, ln.credit) for ln in active.lines.all())
            if current == desired and active.date == on:
                return None
            _reverse(active)
        if not desired:
            return None
        last = (
            JournalEntry.objects.for_org(org)
            .filter(source_type=source_type, source_id=source_id, kind=EntryKind.POST)
            .aggregate(r=Max("revision"))["r"]
        )
        entry = JournalEntry.objects.create(
            org=org,
            date=on,
            narration=narration[:NARRATION_MAX],
            source_type=source_type,
            source_id=source_id,
            kind=EntryKind.POST,
            revision=(last or 0) + 1,
        )
        JournalLine.objects.bulk_create(
            JournalLine(entry=entry, account_id=account_id, debit=dr, credit=cr)
            for account_id, dr, cr in desired
        )
        return entry


def _reverse(entry: JournalEntry) -> JournalEntry:
    lines = list(entry.lines.all())
    reversal = JournalEntry.objects.create(
        org_id=entry.org_id,
        date=entry.date,
        narration=f"Reversal: {entry.narration}"[:NARRATION_MAX],
        source_type=entry.source_type,
        source_id=entry.source_id,
        kind=EntryKind.REVERSAL,
        revision=entry.revision,
        reversal_of=entry,
    )
    swapped = reverse([_as_posting(ln) for ln in lines])
    JournalLine.objects.bulk_create(
        JournalLine(entry=reversal, account_id=p.ref.id, debit=p.debit, credit=p.credit)
        for p in swapped
    )
    return reversal


def _as_posting(line: JournalLine) -> Posting:
    return Posting(Ref("account", str(line.account_id)), line.debit, line.credit)


def backfill(org: Organization) -> dict[str, Any]:
    """§15.8: idempotent; a source that cannot post is reported, never hidden."""
    ensure_chart(org)
    posted = set(
        JournalEntry.objects.for_org(org)
        .filter(source_type=SourceType.INVOICE)
        .values_list("source_id", flat=True)
    )
    invoices = Invoice.objects.for_org(org).filter(
        Q(status=InvoiceStatus.CONFIRMED) | Q(pk__in=list(posted))
    )
    counts: dict[str, Any] = {"invoices": 0, "payments": 0, "failed": []}
    for inv in invoices.select_related("party").iterator():
        try:
            counts["invoices"] += sync_invoice(inv) is not None
        except PostingError as exc:
            counts["failed"].append(f"invoice {inv.invoice_number} ({inv.pk}): {exc}")
    for payment in Payment.objects.for_org(org).select_related("party").iterator():
        try:
            counts["payments"] += sync_payment(payment) is not None
        except PostingError as exc:
            counts["failed"].append(f"payment {payment.pk}: {exc}")
    return counts
