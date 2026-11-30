"""/api/ledger/* and the §15.5 statements end to end: opening CSV → confirmed invoices →
payments, then the invariants through the API. Tenancy and roles per §12."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.tests.test_tenancy import _registered_viewsets
from apps.invoices.factories import InvoiceFactory, LineFactory
from apps.ledger.services.posting import sync_payment
from apps.ledger.views import AccountViewSet, FinancialStatementViewSet, JournalEntryViewSet
from apps.payments.factories import PaymentFactory

pytestmark = pytest.mark.django_db
D = Decimal
FY = "2026-27"


def _csv(text: str) -> SimpleUploadedFile:
    return SimpleUploadedFile("opening.csv", text.encode(), content_type="text/csv")


def _opening(client, text: str, fy: str = FY):  # type: ignore[no-untyped-def]
    return client.post("/api/ledger/opening-balances", {"fy": fy, "file": _csv(text)})


@pytest.fixture
def books(client_a, org_a):  # type: ignore[no-untyped-def]
    """Opening cash 5,00,000 / capital; July sale 11,800; July purchase 5,900; August receipt
    11,800 in cash and payment 5,900 by NEFT (no bank match)."""
    org = org_a.org
    r = _opening(client_a, "account,debit,credit\n1400,500000,0\nCapital,0,500000\n")
    assert r.status_code == 200, r.content
    sale = InvoiceFactory(org=org, direction="outward")
    LineFactory(invoice=sale)
    buy = InvoiceFactory(
        org=org, taxable_value=D("5000"), cgst=D("450"), sgst=D("450"), total=D("5900")
    )
    LineFactory(
        invoice=buy,
        unit_price=D("5000"),
        taxable_value=D("5000"),
        cgst=D("450"),
        sgst=D("450"),
        line_total=D("5900"),
    )
    for inv in (sale, buy):
        assert (
            client_a.post(f"/api/invoices/{inv.id}/confirm/", {}, format="json").status_code == 200
        )
    sync_payment(PaymentFactory(org=org, party=sale.party, method="cash", date=date(2026, 8, 1)))
    sync_payment(
        PaymentFactory(
            org=org, party=buy.party, direction="made", amount=D("5900"), date=date(2026, 8, 5)
        )
    )
    return org


def _cash_account(client) -> dict:  # type: ignore[no-untyped-def]
    results = client.get("/api/ledger/accounts/?q=1400").json()["results"]
    return next(a for a in results if a["code"] == "1400")


def _total(statement: dict, key: str) -> list[str]:
    return next(t["amounts"] for t in statement["totals"] if t["key"] == key)


def _row(statement: dict, section: str, key: str) -> list[str]:
    sec = next(s for s in statement["sections"] if s["key"] == section)
    return next(r["amounts"] for r in sec["rows"] if r["key"] == key)


def test_trial_balance_balances(client_a, books) -> None:  # type: ignore[no-untyped-def]
    tb = client_a.get("/api/ledger/trial-balance?as_of=2026-08-31").json()
    assert tb["totals"] == {"debit": "517700.00", "credit": "517700.00"}
    assert tb["meta"]["basis"] == "accrual" and tb["meta"]["fy"] == FY
    assert {"pending_count", "invoice_count", "period"} <= set(tb["meta"])


def test_statement_invariants_hold_through_the_api(client_a, books) -> None:  # type: ignore[no-untyped-def]
    pnl = client_a.get(f"/api/reports/pnl-statement?fy={FY}").json()
    assert pnl["columns"][0]["key"] == "2026-04" and pnl["columns"][-1]["key"] == "total"
    fy_profit = D(_total(pnl, "net_profit")[-1])
    assert fy_profit == D("5000.00")

    bs = client_a.get("/api/reports/balance-sheet?as_of=2027-03-31").json()
    bs_open = client_a.get("/api/reports/balance-sheet?as_of=2026-03-31").json()
    assert _total(bs, "difference") == ["0.00"]
    assert _total(bs, "total_assets") == _total(bs, "total_equity_and_liabilities")
    surplus_move = D(_row(bs, "equity", "surplus")[0]) - D(_row(bs_open, "equity", "surplus")[0])
    assert surplus_move == fy_profit

    cf = client_a.get(f"/api/reports/cash-flow?fy={FY}").json()
    assert _total(cf, "opening_cash")[-1] == "500000.00"  # opening balances are not FY flows
    assert _total(cf, "closing_cash")[-1] == _row(bs, "current_assets", "cash_and_equivalents")[0]
    assert _total(cf, "closing_cash")[-1] == "505900.00"


def test_monthly_columns_and_single_month(client_a, books) -> None:  # type: ignore[no-untyped-def]
    july = client_a.get("/api/reports/pnl-statement?month=2026-07").json()
    assert [c["key"] for c in july["columns"]] == ["2026-07"]
    assert _total(july, "net_profit") == ["5000.00"]
    bs = client_a.get(f"/api/reports/balance-sheet?fy={FY}").json()
    assert bs["columns"][0]["key"] == "2026-04-30"
    assert all(d == "0.00" for d in _total(bs, "difference"))
    aug = client_a.get("/api/reports/cash-flow?month=2026-08").json()
    assert _row(aug, "operating", "trade_receivables") == ["11800.00"]


def test_ratios(client_a, books) -> None:  # type: ignore[no-untyped-def]
    r = client_a.get("/api/reports/ratios?as_of=2026-08-31").json()
    got = {x["key"]: x["value"] for x in r["ratios"]}
    assert got["gross_margin_pct"] == "100.0"  # uncategorised spend is not a direct expense
    assert got["net_margin_pct"] == "50.0"  # 5,000 / 10,000
    assert got["return_on_equity_pct"] == "1.0"  # 5,000 / avg(5,00,000, 5,05,000)
    assert got["current_ratio"] == "281.56"  # 5,06,800 / 1,800
    assert "dso_days" in r and r["meta"]["basis"] == "accrual"


def test_account_list_and_statement_with_running_balance(client_a, books) -> None:  # type: ignore[no-untyped-def]
    cash = _cash_account(client_a)
    assert (cash["name"], cash["balance"]) == ("Cash", "511800.00")
    st = client_a.get(
        f"/api/ledger/accounts/{cash['id']}/statement/?from=2026-04-01&to=2026-08-31"
    ).json()
    assert st["opening_balance"] == "500000.00"
    assert [ln["balance"] for ln in st["lines"]] == ["511800.00"]
    assert st["closing_balance"] == "511800.00"
    receivables = client_a.get("/api/ledger/accounts/?group=trade_receivables").json()["results"]
    assert {a["code"][:3] for a in receivables} == {"120", "DR-"}


def test_journal_lists_entries_with_lines(client_a, books) -> None:  # type: ignore[no-untyped-def]
    entries = client_a.get("/api/ledger/journal/?source_type=invoice").json()["results"]
    assert len(entries) == 2
    assert all(
        sum(D(ln["debit"]) for ln in e["lines"]) == sum(D(ln["credit"]) for ln in e["lines"])
        for e in entries
    )


def test_unbalanced_opening_balances_name_the_difference(client_a) -> None:  # type: ignore[no-untyped-def]
    r = _opening(client_a, "account,debit,credit\n1400,500250,0\n3100,0,500000\n")
    assert r.status_code == 400
    assert "debits exceed credits by 250.00" in r.json()["detail"]


@pytest.mark.parametrize(
    ("csv_text", "message"),
    [
        ("account,debit,credit\n4100,0,10\n1400,10,0\n", "Sales is income"),
        ("account,debit,credit\nNope,10,0\n", "unknown account 'Nope'"),
        ("account,debit,credit\n1400,abc,0\n", "is not an amount"),
        ("account,debit,credit\n1400,1.001,0\n", "more than 2 decimal places"),
        ("ledger,amount\n1400,10\n", "CSV needs columns"),
        ("account,debit,credit\n", "No opening-balance rows"),
    ],
)
def test_opening_balance_csv_is_validated(client_a, csv_text: str, message: str) -> None:  # type: ignore[no-untyped-def]
    r = _opening(client_a, csv_text)
    assert r.status_code == 400 and message in r.json()["detail"]


def test_opening_balance_bad_fy_and_non_utf8_are_400(client_a) -> None:  # type: ignore[no-untyped-def]
    assert _opening(client_a, "account,debit,credit\n", fy="2026-28").status_code == 400
    r = client_a.post(
        "/api/ledger/opening-balances",
        {"fy": FY, "file": SimpleUploadedFile("o.csv", b"\xff\xfe\x00")},
    )
    assert r.status_code == 400 and "UTF-8" in r.json()["detail"]


def test_reimporting_opening_balances_reverses_the_previous_import(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    first = "account,debit,credit\n1400,1000,0\n3100,0,1000\n"
    assert _opening(client_a, first).json()["changed"] is True
    assert _opening(client_a, first).json()["changed"] is False  # identical → no new entry
    second = "account,debit,credit\n1400,2000,0\n3100,0,2000\n"
    entry = _opening(client_a, second).json()["entry"]
    assert entry["date"] == "2026-03-31" and entry["revision"] == 2
    tb = client_a.get("/api/ledger/trial-balance?as_of=2026-04-01").json()
    assert tb["totals"]["debit"] == "2000.00"


def test_viewer_cannot_import_opening_balances(viewer_client) -> None:  # type: ignore[no-untyped-def]
    r = _opening(viewer_client, "account,debit,credit\n1400,1,0\n3100,0,1\n")
    assert r.status_code == 403


def test_bad_fy_or_month_is_400(client_a) -> None:  # type: ignore[no-untyped-def]
    assert client_a.get("/api/reports/pnl-statement?fy=2026").status_code == 400
    assert client_a.get("/api/reports/cash-flow?month=2026-13").status_code == 400
    assert client_a.get("/api/reports/balance-sheet?as_of=yesterday").status_code == 400
    assert client_a.get("/api/ledger/accounts/").status_code == 200
    acct = client_a.get("/api/ledger/accounts/").json()["results"][0]["id"]
    r = client_a.get(f"/api/ledger/accounts/{acct}/statement/?from=2026-05-01&to=2026-04-01")
    assert r.status_code == 400


def test_other_orgs_ledger_is_invisible(client_a, client_b, books) -> None:  # type: ignore[no-untyped-def]
    cash_id = _cash_account(client_a)["id"]
    assert client_b.get(f"/api/ledger/accounts/{cash_id}/").status_code == 404
    assert client_b.get(f"/api/ledger/accounts/{cash_id}/statement/").status_code == 404
    assert client_b.get("/api/ledger/journal/").json()["results"] == []
    tb = client_b.get("/api/ledger/trial-balance?as_of=2026-08-31").json()
    assert tb["rows"] == [] and tb["totals"]["debit"] == "0.00"


def test_existing_report_routes_still_resolve(client_a) -> None:  # type: ignore[no-untyped-def]
    assert client_a.get("/api/reports/summary").status_code == 200
    assert client_a.get("/api/reports/nope").status_code == 404


def test_tenancy_walk_covers_the_ledger_viewsets() -> None:
    registered = set(_registered_viewsets())
    assert {AccountViewSet, JournalEntryViewSet, FinancialStatementViewSet} <= registered


def test_confirm_with_an_inconsistent_header_is_refused_not_500(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    inv = InvoiceFactory(org=org_a.org, total=D("99"))
    r = client_a.post(f"/api/invoices/{inv.id}/confirm/", {}, format="json")
    assert r.status_code == 400 and "does not balance" in r.json()["detail"]
    inv.refresh_from_db()
    assert inv.status == "needs_review"
