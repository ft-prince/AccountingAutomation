"""Cost-centre margin arithmetic (PROJECT_SPECS §17), real rupee numbers."""

from decimal import Decimal

from apps.costing.domain import CentreTotals, invoice_cost, margin_row


def test_margin_and_percentage_round_half_up() -> None:
    row = margin_row(CentreTotals(revenue=Decimal("100000.00"), cost=Decimal("61800.00")))
    assert row.margin == Decimal("38200.00")
    assert row.margin_pct == Decimal("38.2")


def test_loss_making_centre_has_negative_margin() -> None:
    row = margin_row(CentreTotals(revenue=Decimal("50000.00"), cost=Decimal("62500.50")))
    assert row.margin == Decimal("-12500.50")
    assert row.margin_pct == Decimal("-25.0")


def test_no_revenue_means_no_percentage() -> None:
    row = margin_row(CentreTotals(revenue=Decimal("0"), cost=Decimal("11800.00")))
    assert row.margin == Decimal("-11800.00")
    assert row.margin_pct is None


def test_cost_is_taxable_value_when_itc_is_claimable() -> None:
    assert invoice_cost(Decimal("10000.00"), Decimal("1800.00"), itc_eligible=True) == Decimal(
        "10000.00"
    )


def test_blocked_itc_gst_is_part_of_the_cost() -> None:
    assert invoice_cost(Decimal("10000.00"), Decimal("1800.00"), itc_eligible=False) == Decimal(
        "11800.00"
    )
