"""Cost-centre margin arithmetic (PROJECT_SPECS §17). Pure: no Django, no I/O."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

PAISA = Decimal("0.01")
TENTH = Decimal("0.1")


@dataclass(frozen=True)
class CentreTotals:
    revenue: Decimal
    cost: Decimal


@dataclass(frozen=True)
class MarginRow:
    revenue: Decimal
    cost: Decimal
    margin: Decimal
    margin_pct: Decimal | None  # None when there is no revenue to divide by


def invoice_cost(taxable_value: Decimal, gst: Decimal, *, itc_eligible: bool) -> Decimal:
    """A bill's cost to the business: taxable value, plus GST only when it cannot be claimed back
    (blocked or ineligible ITC, §3.7) — the same rule the ledger uses (§15)."""
    return taxable_value if itc_eligible else taxable_value + gst


def margin_row(totals: CentreTotals) -> MarginRow:
    revenue = totals.revenue.quantize(PAISA, ROUND_HALF_UP)
    cost = totals.cost.quantize(PAISA, ROUND_HALF_UP)
    margin = revenue - cost
    pct = (margin / revenue * 100).quantize(TENTH, ROUND_HALF_UP) if revenue else None
    return MarginRow(revenue, cost, margin, pct)
