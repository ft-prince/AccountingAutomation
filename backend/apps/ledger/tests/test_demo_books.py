"""The shipped demo org (≈15 months of invoices, payments, bank rows) posts without a single
failure and its statements satisfy the §15.5 invariants."""

from datetime import date
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.accounts.models import Organization
from apps.ledger.services import reports

pytestmark = pytest.mark.django_db
TODAY = date(2026, 9, 4)


def _total(statement: dict, key: str) -> list[str]:
    return next(t["amounts"] for t in statement["totals"] if t["key"] == key)


def test_demo_books_post_cleanly_and_balance() -> None:
    out = StringIO()
    call_command("generate_demo_data", today=TODAY.isoformat(), stdout=out)
    assert ", 0 failed" in out.getvalue()
    org = Organization.objects.get(name="Nexren Demo")

    tb = reports.trial_balance_report(org, TODAY)
    assert tb["totals"]["debit"] == tb["totals"]["credit"] != "0.00"

    for fy in ("2025-26", "2026-27"):
        bs = reports.balance_sheet_report(org, None, fy, TODAY)
        assert set(_total(bs, "difference")) == {"0.00"}
        cf = reports.cash_flow_report(org, fy, None, TODAY)
        cash = next(
            r["amounts"]
            for s in bs["sections"]
            for r in s["rows"]
            if r["key"] == "cash_and_equivalents"
        )
        assert _total(cf, "closing_cash")[:-1] == cash  # every month-end
        pnl = reports.pnl_statement(org, fy, None, TODAY)
        start = reports.balance_sheet_report(
            org, reports.fy_months(fy, TODAY)[0].start - reports.DAY, None, TODAY
        )
        surplus = [
            Decimal(r["amounts"][-1])
            for b in (start, bs)
            for s in b["sections"]
            for r in s["rows"]
            if r["key"] == "surplus"
        ]
        assert Decimal(_total(pnl, "net_profit")[-1]) == surplus[1] - surplus[0]
