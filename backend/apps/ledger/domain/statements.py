"""Trial balance, P&L, balance sheet and cash flow from per-account balances. PROJECT_SPECS §15.5.

Pure. Inputs are signed balances per account id (Σ debit − Σ credit), already aggregated in the
database. A statement has one amount per column (months of a FY, or a single period)."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from apps.ledger.domain.chart import (
    DEBIT_NATURES,
    GROUP_BY_KEY,
    GROUPS,
    PNL_NATURES,
    CashflowClass,
    Group,
    Nature,
)

ZERO = Decimal("0")
Balances = Mapping[str, Decimal]
Vector = tuple[Decimal, ...]


@dataclass(frozen=True)
class AccountInfo:
    id: str
    code: str
    name: str
    group: str

    @property
    def nature(self) -> Nature:
        return GROUP_BY_KEY[self.group].nature


@dataclass(frozen=True)
class Line:
    key: str
    label: str
    amounts: Vector
    account_id: str | None = None
    code: str = ""


@dataclass(frozen=True)
class Section:
    key: str
    label: str
    rows: tuple[Line, ...]
    total: Vector


@dataclass(frozen=True)
class Statement:
    sections: tuple[Section, ...]
    totals: tuple[Line, ...]

    def section(self, key: str) -> Section:
        return next(s for s in self.sections if s.key == key)

    def total(self, key: str) -> Vector:
        return next(t.amounts for t in self.totals if t.key == key)


def _presented(nature: Nature, signed: Decimal) -> Decimal:
    """Assets and expenses read debit-positive; liabilities, equity and income credit-positive."""
    return signed if nature in DEBIT_NATURES else -signed


def _vsum(vectors: Sequence[Vector], width: int) -> Vector:
    return tuple(sum((v[i] for v in vectors), ZERO) for i in range(width))


def _vsub(a: Vector, b: Vector) -> Vector:
    return tuple(x - y for x, y in zip(a, b, strict=True))


def group_vector(
    accounts: Sequence[AccountInfo], columns: Sequence[Balances], group: Group
) -> Vector:
    members = [a.id for a in accounts if a.group == group.key]
    return tuple(
        _presented(group.nature, sum((col.get(a, ZERO) for a in members), ZERO)) for col in columns
    )


def net_profit(accounts: Sequence[AccountInfo], balances: Balances) -> Decimal:
    """Σ (income − expense) = −Σ signed balance of every P&L account."""
    return -sum((balances.get(a.id, ZERO) for a in accounts if a.nature in PNL_NATURES), ZERO)


# --- trial balance ---------------------------------------------------------------


@dataclass(frozen=True)
class TrialBalanceRow:
    account: AccountInfo
    debit: Decimal
    credit: Decimal


@dataclass(frozen=True)
class TrialBalance:
    rows: tuple[TrialBalanceRow, ...]
    debit: Decimal
    credit: Decimal


def trial_balance(accounts: Sequence[AccountInfo], balances: Balances) -> TrialBalance:
    rows = tuple(
        TrialBalanceRow(a, max(v, ZERO), max(-v, ZERO))
        for a in sorted(accounts, key=lambda a: a.code)
        if (v := balances.get(a.id, ZERO)) != 0
    )
    return TrialBalance(
        rows, sum((r.debit for r in rows), ZERO), sum((r.credit for r in rows), ZERO)
    )


# --- P&L ---------------------------------------------------------------------------

PNL_GROUPS = ("revenue_from_operations", "other_income", "direct_expenses", "other_expenses")


def profit_and_loss(accounts: Sequence[AccountInfo], columns: Sequence[Balances]) -> Statement:
    """`columns` are period MOVEMENTS. Rows per account; accounts with no movement are omitted."""
    width = len(columns)
    sections = []
    for key in PNL_GROUPS:
        group = GROUP_BY_KEY[key]
        rows = tuple(
            Line(a.id, a.name, amounts, account_id=a.id, code=a.code)
            for a in sorted(accounts, key=lambda a: a.code)
            if a.group == key
            and any(
                amounts := tuple(_presented(group.nature, col.get(a.id, ZERO)) for col in columns)
            )
        )
        sections.append(Section(key, group.label, rows, _vsum([r.amounts for r in rows], width)))
    rev, other_income, direct, other_exp = (s.total for s in sections)
    income = _vsum([rev, other_income], width)
    expenses = _vsum([direct, other_exp], width)
    return Statement(
        tuple(sections),
        (
            Line("total_income", "Total income", income),
            Line("gross_profit", "Gross profit", _vsub(rev, direct)),
            Line("total_expenses", "Total expenses", expenses),
            Line("net_profit", "Net profit", _vsub(income, expenses)),
        ),
    )


# --- balance sheet --------------------------------------------------------------------

BS_SECTIONS: tuple[tuple[str, str, Callable[[Group], bool]], ...] = (
    ("equity", "Equity", lambda g: g.nature == Nature.EQUITY),
    (
        "non_current_liabilities",
        "Non-current liabilities",
        lambda g: g.nature == Nature.LIABILITY and not g.is_current,
    ),
    (
        "current_liabilities",
        "Current liabilities",
        lambda g: g.nature == Nature.LIABILITY and g.is_current,
    ),
    (
        "non_current_assets",
        "Non-current assets",
        lambda g: g.nature == Nature.ASSET and not g.is_current,
    ),
    ("current_assets", "Current assets", lambda g: g.nature == Nature.ASSET and g.is_current),
)


def balance_sheet(accounts: Sequence[AccountInfo], columns: Sequence[Balances]) -> Statement:
    """`columns` are CUMULATIVE balances at each date. Rows per group; surplus under equity."""
    width = len(columns)
    surplus = Line("surplus", "Surplus in P&L", tuple(net_profit(accounts, col) for col in columns))
    sections = []
    for key, label, member in BS_SECTIONS:
        rows = [
            Line(g.key, g.label, group_vector(accounts, columns, g)) for g in GROUPS if member(g)
        ]
        if key == "equity":
            rows.append(surplus)
        sections.append(Section(key, label, tuple(rows), _vsum([r.amounts for r in rows], width)))
    equity, ncl, cl, nca, ca = (s.total for s in sections)
    liabilities = _vsum([ncl, cl], width)
    e_and_l = _vsum([equity, liabilities], width)
    assets = _vsum([nca, ca], width)
    return Statement(
        tuple(sections),
        (
            Line("total_equity", "Total equity", equity),
            Line("total_liabilities", "Total liabilities", liabilities),
            Line("total_equity_and_liabilities", "Total equity and liabilities", e_and_l),
            Line("total_assets", "Total assets", assets),
            Line("difference", "Difference", _vsub(assets, e_and_l)),
        ),
    )


# --- cash flow (indirect) ----------------------------------------------------------------

CF_SECTIONS = (
    ("operating", "Operating activities", CashflowClass.OPERATING),
    ("investing", "Investing activities", CashflowClass.INVESTING),
    ("financing", "Financing activities", CashflowClass.FINANCING),
)
BS_NATURES = frozenset({Nature.ASSET, Nature.LIABILITY, Nature.EQUITY})


def _cash(accounts: Sequence[AccountInfo], col: Balances) -> Decimal:
    group = GROUP_BY_KEY["cash_and_equivalents"]
    return group_vector(accounts, [col], group)[0]


def cash_flow(
    accounts: Sequence[AccountInfo], opening: Sequence[Balances], closing: Sequence[Balances]
) -> Statement:
    """Per column: opening = cumulative balances the day before, closing = at the period end.
    Each non-cash balance-sheet group contributes −Δ(debit balance) to its cash-flow class."""
    width = len(closing)
    movements = [
        {a.id: c.get(a.id, ZERO) - o.get(a.id, ZERO) for a in accounts}
        for o, c in zip(opening, closing, strict=True)
    ]
    sections = []
    for key, label, cls in CF_SECTIONS:
        rows = [
            Line(
                g.key,
                g.label,
                tuple(
                    -sum((m[a.id] for a in accounts if a.group == g.key), ZERO) for m in movements
                ),
            )
            for g in GROUPS
            if g.nature in BS_NATURES and g.cashflow_class == cls
        ]
        if cls == CashflowClass.OPERATING:
            profit = tuple(net_profit(accounts, m) for m in movements)
            rows.insert(0, Line("net_profit", "Net profit", profit))
        sections.append(Section(key, label, tuple(rows), _vsum([r.amounts for r in rows], width)))
    net_change = _vsum([s.total for s in sections], width)
    opening_cash = tuple(_cash(accounts, o) for o in opening)
    return Statement(
        tuple(sections),
        (
            Line("net_change", "Net change in cash", net_change),
            Line("opening_cash", "Opening cash and cash equivalents", opening_cash),
            Line(
                "closing_cash",
                "Closing cash and cash equivalents",
                _vsum([opening_cash, net_change], width),
            ),
        ),
    )
