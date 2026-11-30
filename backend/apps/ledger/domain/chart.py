"""Groups and the seeded chart of accounts. PROJECT_SPECS §15.2, §15.3. Pure data."""

from dataclasses import dataclass
from enum import StrEnum


class Nature(StrEnum):
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    INCOME = "income"
    EXPENSE = "expense"


class CashflowClass(StrEnum):
    OPERATING = "operating"
    INVESTING = "investing"
    FINANCING = "financing"
    CASH = "cash"


DEBIT_NATURES = frozenset({Nature.ASSET, Nature.EXPENSE})
PNL_NATURES = frozenset({Nature.INCOME, Nature.EXPENSE})


@dataclass(frozen=True)
class Group:
    key: str
    label: str
    nature: Nature
    is_current: bool
    cashflow_class: CashflowClass


_OP, _INV, _FIN, _CASH = (
    CashflowClass.OPERATING,
    CashflowClass.INVESTING,
    CashflowClass.FINANCING,
    CashflowClass.CASH,
)

# §15.2, in Schedule III presentation order.
GROUPS: tuple[Group, ...] = (
    Group("share_capital", "Share capital", Nature.EQUITY, False, _FIN),
    Group("other_equity", "Other equity", Nature.EQUITY, False, _FIN),
    Group("borrowings", "Borrowings", Nature.LIABILITY, False, _FIN),
    Group("trade_payables", "Trade payables", Nature.LIABILITY, True, _OP),
    Group("other_current_liabilities", "Other current liabilities", Nature.LIABILITY, True, _OP),
    Group("property_plant_equipment", "Property, plant and equipment", Nature.ASSET, False, _INV),
    Group("trade_receivables", "Trade receivables", Nature.ASSET, True, _OP),
    Group("other_current_assets", "Other current assets", Nature.ASSET, True, _OP),
    Group("cash_and_equivalents", "Cash and cash equivalents", Nature.ASSET, True, _CASH),
    Group("revenue_from_operations", "Revenue from operations", Nature.INCOME, False, _OP),
    Group("other_income", "Other income", Nature.INCOME, False, _OP),
    Group("direct_expenses", "Direct expenses", Nature.EXPENSE, False, _OP),
    Group("other_expenses", "Other expenses", Nature.EXPENSE, False, _OP),
)
GROUP_BY_KEY: dict[str, Group] = {g.key: g for g in GROUPS}


@dataclass(frozen=True)
class SeedAccount:
    key: str  # stable handle the posting rules use; the code is what users see
    code: str
    name: str
    group: str


# §15.3
SEED_ACCOUNTS: tuple[SeedAccount, ...] = (
    SeedAccount("fixed_assets", "1100", "Fixed Assets", "property_plant_equipment"),
    SeedAccount("sundry_debtors", "1200", "Sundry Debtors", "trade_receivables"),
    SeedAccount("input_cgst", "1300", "Input CGST", "other_current_assets"),
    SeedAccount("input_sgst", "1301", "Input SGST", "other_current_assets"),
    SeedAccount("input_igst", "1302", "Input IGST", "other_current_assets"),
    SeedAccount("input_cess", "1303", "Input Cess", "other_current_assets"),
    SeedAccount("cash", "1400", "Cash", "cash_and_equivalents"),
    SeedAccount("bank_unassigned", "1410", "Bank — Unassigned", "cash_and_equivalents"),
    SeedAccount("loans", "2100", "Loans", "borrowings"),
    SeedAccount("sundry_creditors", "2200", "Sundry Creditors", "trade_payables"),
    SeedAccount("output_cgst", "2300", "Output CGST", "other_current_liabilities"),
    SeedAccount("output_sgst", "2301", "Output SGST", "other_current_liabilities"),
    SeedAccount("output_igst", "2302", "Output IGST", "other_current_liabilities"),
    SeedAccount("output_cess", "2303", "Output Cess", "other_current_liabilities"),
    SeedAccount("capital", "3100", "Capital", "share_capital"),
    SeedAccount("retained_earnings", "3200", "Retained Earnings", "other_equity"),
    SeedAccount("opening_difference", "3300", "Opening Balance Difference", "other_equity"),
    SeedAccount("sales", "4100", "Sales", "revenue_from_operations"),
    SeedAccount("other_income", "4200", "Other Income", "other_income"),
    SeedAccount("round_off", "5200", "Round Off", "other_expenses"),
    SeedAccount("uncategorised", "5900", "Uncategorised Expenses", "other_expenses"),
)
SEED_BY_KEY: dict[str, SeedAccount] = {s.key: s for s in SEED_ACCOUNTS}


def category_group(category_name: str, cogs_categories: frozenset[str]) -> str:
    """§15.3: a COGS category (§7.2) is a direct expense; every other category is not."""
    return "direct_expenses" if category_name in cogs_categories else "other_expenses"
