"""Key financial ratios. PROJECT_SPECS §15.6. Pure.

A ratio whose denominator is ≤ 0 is None — never a number. DSO/DPO live in §7.2 dso-dpo."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from apps.ledger.domain.chart import GROUP_BY_KEY, GROUPS, Nature
from apps.ledger.domain.statements import (
    ZERO,
    AccountInfo,
    Balances,
    group_vector,
    net_profit,
)

RATIO_PLACES = Decimal("0.01")
PCT_PLACES = Decimal("0.1")
MONEY_PLACES = Decimal("0.01")
HUNDRED = Decimal("100")


@dataclass(frozen=True)
class Ratio:
    key: str
    label: str
    value: Decimal | None
    unit: str  # x | pct | inr
    formula: str


def _sum_groups(
    accounts: Sequence[AccountInfo], balances: Balances, nature: Nature, **kw: bool
) -> Decimal:
    return sum(
        (
            group_vector(accounts, [balances], g)[0]
            for g in GROUPS
            if g.nature == nature and all(getattr(g, k) == v for k, v in kw.items())
        ),
        ZERO,
    )


def equity(accounts: Sequence[AccountInfo], balances: Balances) -> Decimal:
    """Equity groups plus the Surplus in P&L (§15.5)."""
    return _sum_groups(accounts, balances, Nature.EQUITY) + net_profit(accounts, balances)


def _div(
    num: Decimal, den: Decimal, places: Decimal, scale: Decimal = Decimal("1")
) -> Decimal | None:
    if den <= 0:
        return None
    return (num * scale / den).quantize(places, rounding=ROUND_HALF_UP)


def ratios(
    accounts: Sequence[AccountInfo], closing: Balances, fy_opening: Balances, fytd: Balances
) -> tuple[Ratio, ...]:
    """`closing` at D, `fy_opening` the day before the FY starts, `fytd` movements FY start..D."""
    current_assets = _sum_groups(accounts, closing, Nature.ASSET, is_current=True)
    current_liabilities = _sum_groups(accounts, closing, Nature.LIABILITY, is_current=True)
    borrowings = group_vector(accounts, [closing], GROUP_BY_KEY["borrowings"])[0]
    closing_equity = equity(accounts, closing)
    average_equity = (equity(accounts, fy_opening) + closing_equity) / 2
    revenue = group_vector(accounts, [fytd], GROUP_BY_KEY["revenue_from_operations"])[0]
    direct = group_vector(accounts, [fytd], GROUP_BY_KEY["direct_expenses"])[0]
    profit = net_profit(accounts, fytd)
    current = _div(current_assets, current_liabilities, RATIO_PLACES)
    return (
        Ratio(
            "current_ratio", "Current ratio", current, "x", "current assets / current liabilities"
        ),
        Ratio("quick_ratio", "Quick ratio", current, "x", "current ratio (no inventory in v1)"),
        Ratio(
            "working_capital",
            "Working capital",
            (current_assets - current_liabilities).quantize(MONEY_PLACES),
            "inr",
            "current assets − current liabilities",
        ),
        Ratio(
            "debt_equity",
            "Debt-equity",
            _div(borrowings, closing_equity, RATIO_PLACES),
            "x",
            "borrowings / equity",
        ),
        Ratio(
            "gross_margin_pct",
            "Gross margin",
            _div(revenue - direct, revenue, PCT_PLACES, HUNDRED),
            "pct",
            "(revenue − direct expenses) / revenue, FY to date",
        ),
        Ratio(
            "net_margin_pct",
            "Net margin",
            _div(profit, revenue, PCT_PLACES, HUNDRED),
            "pct",
            "net profit / revenue, FY to date",
        ),
        Ratio(
            "return_on_equity_pct",
            "Return on equity",
            _div(profit, average_equity, PCT_PLACES, HUNDRED),
            "pct",
            "net profit FY to date / average equity (not annualised)",
        ),
    )
