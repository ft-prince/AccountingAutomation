"""§15.3 chart, §15.4 G1–G8 through the real invoice/payment services, §15.8 backfill."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.accounts.factories import OrganizationFactory
from apps.invoices import services as invoice_services
from apps.invoices.factories import InvoiceFactory, LineFactory
from apps.invoices.models import InvoiceStatus
from apps.ledger.domain.chart import SEED_ACCOUNTS
from apps.ledger.models import Account, EntryKind, JournalEntry, JournalLine
from apps.ledger.services.posting import backfill, sync_invoice, sync_payment
from apps.parties.factories import CategoryFactory
from apps.payments.factories import BankAccountFactory, PaymentFactory, TransactionFactory
from apps.payments.services.matching import apply_match

pytestmark = pytest.mark.django_db
D = Decimal


def _balances(org) -> dict[str, Decimal]:  # type: ignore[no-untyped-def]
    out: dict[str, Decimal] = {}
    for ln in JournalLine.objects.filter(entry__org=org).select_related("account"):
        out[ln.account.code] = out.get(ln.account.code, D("0")) + ln.debit - ln.credit
    return {k: v for k, v in out.items() if v}


def _outward(org, **kw):  # type: ignore[no-untyped-def]
    inv = InvoiceFactory(org=org, direction="outward", **kw)
    LineFactory(invoice=inv)
    return inv


def _confirm(inv):  # type: ignore[no-untyped-def]
    return invoice_services.set_status(inv, InvoiceStatus.CONFIRMED, actor=None)


def test_new_org_gets_the_seeded_chart() -> None:
    org = OrganizationFactory()
    codes = set(Account.objects.for_org(org).values_list("code", flat=True))
    assert codes == {s.code for s in SEED_ACCOUNTS}
    assert Account.objects.for_org(org).get(code="4100").name == "Sales"


def test_confirm_posts_outward_invoice_and_creates_the_customer_ledger() -> None:
    org = OrganizationFactory()
    inv = _confirm(_outward(org))
    entry = JournalEntry.objects.for_org(org).get(source_id=str(inv.pk))
    assert (entry.date, entry.kind, entry.revision) == (date(2026, 7, 15), "post", 1)
    party_ledger = Account.objects.for_org(org).get(party=inv.party)
    assert party_ledger.group == "trade_receivables"
    assert party_ledger.code.startswith("DR-")
    assert _balances(org) == {
        party_ledger.code: D("11800"),
        "4100": D("-10000"),
        "2300": D("-900"),
        "2301": D("-900"),
    }


def test_reject_after_confirm_reverses_and_reconfirm_posts_revision_2() -> None:
    org = OrganizationFactory()
    inv = _confirm(_outward(org))
    invoice_services.set_status(inv, InvoiceStatus.REJECTED, actor=None, reason="wrong party")
    assert _balances(org) == {}
    reversal = JournalEntry.objects.for_org(org).get(kind=EntryKind.REVERSAL)
    assert reversal.date == date(2026, 7, 15)  # §15.4 G7: dated as the entry it reverses
    assert reversal.reversal_of.kind == EntryKind.POST
    _confirm(inv)
    assert JournalEntry.objects.for_org(org).filter(kind="post").count() == 2
    assert JournalEntry.objects.for_org(org).latest("created_at").revision == 2
    assert _balances(org)["4100"] == D("-10000")


def test_editing_a_confirmed_invoice_reverses_and_reposts() -> None:
    org = OrganizationFactory()
    inv = _confirm(_outward(org))
    invoice_services.apply_edit(
        inv,
        {},
        [{"description": "Widget", "quantity": "2", "unit_price": "10000", "rate": "18"}],
        actor=None,
    )
    assert _balances(org)["4100"] == D("-20000")
    assert JournalEntry.objects.for_org(org).count() == 3  # post, reversal, post


def test_sync_is_idempotent() -> None:
    org = OrganizationFactory()
    inv = _confirm(_outward(org))
    assert sync_invoice(inv) is None
    assert JournalEntry.objects.for_org(org).count() == 1


def test_inward_invoice_capitalises_blocked_itc_into_its_category_ledger() -> None:
    org = OrganizationFactory()
    meals = CategoryFactory(org=org, name="Meals & Entertainment", itc_eligible=False)
    hardware = CategoryFactory(org=org, name="Hardware & Equipment", itc_eligible=True)
    inv = InvoiceFactory(
        org=org,
        taxable_value=D("52000"),
        cgst=D("4550"),
        sgst=D("4550"),
        total=D("61100"),
    )
    LineFactory(
        invoice=inv,
        category=hardware,
        taxable_value=D("50000"),
        cgst=D("4500"),
        sgst=D("4500"),
        line_total=D("59000"),
    )
    LineFactory(
        invoice=inv,
        line_no=2,
        category=meals,
        taxable_value=D("2000"),
        cgst=D("50"),
        sgst=D("50"),
        line_total=D("2100"),
    )
    _confirm(inv)
    hw = Account.objects.for_org(org).get(category=hardware)
    ml = Account.objects.for_org(org).get(category=meals)
    assert (hw.group, ml.group) == ("direct_expenses", "other_expenses")  # §15.3 COGS list
    balances = _balances(org)
    assert balances[hw.code] == D("50000")
    assert balances[ml.code] == D("2100")
    assert balances["1300"] == balances["1301"] == D("4500")


def test_payment_without_bank_match_posts_to_unassigned_then_matched_payment_to_its_bank() -> None:
    org = OrganizationFactory()
    inv = _confirm(_outward(org))
    loose = PaymentFactory(org=org, party=inv.party, amount=D("1000"))
    sync_payment(loose)
    bank = BankAccountFactory(org=org)
    txn = TransactionFactory(bank_account=bank, amount=D("10800"))
    inv.refresh_from_db()
    apply_match(txn, [inv], actor=None, status="manual")
    bank_ledger = Account.objects.for_org(org).get(bank_account=bank)
    balances = _balances(org)
    assert balances["1410"] == D("1000")
    assert balances[bank_ledger.code] == D("10800")
    assert Account.objects.for_org(org).get(party=inv.party).code not in balances  # settled


def test_editing_a_payment_reverses_and_reposts() -> None:
    org = OrganizationFactory()
    p = PaymentFactory(org=org, direction="made", method="cash", amount=D("500"))
    sync_payment(p)
    p.amount = D("750")
    p.save()
    sync_payment(p)
    assert _balances(org) == {"1400": D("-750"), "2200": D("750")}


def test_journal_line_check_refuses_both_sides_and_entries_are_append_only() -> None:
    org = OrganizationFactory()
    entry = _confirm(_outward(org)) and JournalEntry.objects.for_org(org).get()
    account = Account.objects.for_org(org).get(code="1400")
    with pytest.raises(IntegrityError), transaction.atomic():
        JournalLine.objects.create(entry=entry, account=account, debit=D("1"), credit=D("1"))
    with pytest.raises(ValueError, match="append-only"):
        entry.save()


def test_backfill_posts_confirmed_history_once_and_reports_failures() -> None:
    org = OrganizationFactory()
    good = _outward(org, status=InvoiceStatus.CONFIRMED)  # confirmed before the ledger existed
    InvoiceFactory(org=org, direction="outward", status="confirmed", total=D("99"))  # header lies
    PaymentFactory(org=org, party=good.party, method="cash")
    counts = backfill(org)
    assert (counts["invoices"], counts["payments"]) == (1, 1)
    assert len(counts["failed"]) == 1 and "does not balance" in counts["failed"][0]
    assert backfill(org)["invoices"] == 0  # idempotent
    call_command("backfill_ledger", org=str(org.pk))
    assert JournalEntry.objects.for_org(org).count() == 2


def test_ledger_rows_do_not_block_deleting_the_org() -> None:
    org = OrganizationFactory()
    sync_payment(PaymentFactory(org=org, method="cash"))
    assert JournalEntry.objects.for_org(org).exists()
    org.delete()  # RESTRICT, not PROTECT: rows deleted in the same cascade are allowed
    assert not JournalEntry.objects.filter(org_id=org.pk).exists()


def test_deleting_a_category_keeps_its_ledger_and_history(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    cat = CategoryFactory(org=org_a.org, name="Studio rent")
    inv = InvoiceFactory(org=org_a.org)
    LineFactory(invoice=inv, category=cat)
    _confirm(inv)
    ledger = Account.objects.for_org(org_a.org).get(category=cat)
    assert client_a.delete(f"/api/categories/{cat.id}/").status_code == 204
    ledger.refresh_from_db()
    assert ledger.category_id is None and ledger.name == "Studio rent"
    assert _balances(org_a.org)[ledger.code] == D("10000")
