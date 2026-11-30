"""§15.5 statements and §15.6 ratios on a two-month rupee scenario, with the §15.5 invariants.
Pure — no database."""

from collections.abc import Mapping
from decimal import Decimal

from apps.ledger.domain.ratios import ratios
from apps.ledger.domain.statements import (
    AccountInfo,
    balance_sheet,
    cash_flow,
    net_profit,
    profit_and_loss,
    trial_balance,
)

D = Decimal

ACCOUNTS = tuple(
    AccountInfo(id=key, code=code, name=key.replace("_", " ").title(), group=group)
    for key, code, group in [
        ("ppe", "1100", "property_plant_equipment"),
        ("debtors", "1200", "trade_receivables"),
        ("in_cgst", "1300", "other_current_assets"),
        ("in_sgst", "1301", "other_current_assets"),
        ("bank", "1400", "cash_and_equivalents"),
        ("loans", "2100", "borrowings"),
        ("creditors", "2200", "trade_payables"),
        ("out_cgst", "2300", "other_current_liabilities"),
        ("out_sgst", "2301", "other_current_liabilities"),
        ("capital", "3100", "share_capital"),
        ("retained", "3200", "other_equity"),
        ("sales", "4100", "revenue_from_operations"),
        ("interest", "4200", "other_income"),
        ("freight", "5100", "direct_expenses"),
        ("software", "5300", "other_expenses"),
    ]
)

# Signed balances: + debit, − credit.
OPENING = {"bank": D("500000"), "capital": D("-500000")}  # as at 31 Mar 2026
APRIL = {  # sale 11,800 · software 59,000 incl. GST · freight 5,000
    "debtors": D("11800"),
    "sales": D("-10000"),
    "out_cgst": D("-900"),
    "out_sgst": D("-900"),
    "software": D("50000"),
    "in_cgst": D("4500"),
    "in_sgst": D("4500"),
    "creditors": D("-64000"),
    "freight": D("5000"),
}
MAY = {  # receipt 11,800 · pay vendor 59,000 · loan 1,00,000 · interest 2,000 · PPE 40,000
    "bank": D("11800") - D("59000") + D("100000") + D("2000") - D("40000"),
    "debtors": D("-11800"),
    "creditors": D("59000"),
    "loans": D("-100000"),
    "interest": D("-2000"),
    "ppe": D("40000"),
}


def _add(*maps: Mapping[str, Decimal]) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for m in maps:
        for k, v in m.items():
            out[k] = out.get(k, D("0")) + v
    return out


END_APRIL = _add(OPENING, APRIL)
END_MAY = _add(OPENING, APRIL, MAY)


def _row(statement, section: str, key: str):  # type: ignore[no-untyped-def]
    return next(r for r in statement.section(section).rows if r.key == key)


# --- trial balance ------------------------------------------------------------


def test_trial_balance_shows_net_balances_on_one_side_and_balances() -> None:
    tb = trial_balance(ACCOUNTS, END_MAY)
    assert tb.debit == tb.credit == D("618800")
    bank = next(r for r in tb.rows if r.account.id == "bank")
    creditors = next(r for r in tb.rows if r.account.id == "creditors")
    assert (bank.debit, bank.credit) == (D("514800"), D("0"))
    assert (creditors.debit, creditors.credit) == (D("0"), D("5000"))
    assert all(r.account.id != "retained" for r in tb.rows)  # zero balances are omitted


# --- P&L -----------------------------------------------------------------------


def test_pnl_monthly_columns() -> None:
    pnl = profit_and_loss(ACCOUNTS, [APRIL, MAY])
    assert pnl.total("total_income") == (D("10000"), D("2000"))
    assert pnl.total("gross_profit") == (D("5000"), D("0"))
    assert pnl.total("total_expenses") == (D("55000"), D("0"))
    assert pnl.total("net_profit") == (D("-45000"), D("2000"))
    assert _row(pnl, "revenue_from_operations", "sales").amounts == (D("10000"), D("0"))
    assert _row(pnl, "other_expenses", "software").code == "5300"
    assert pnl.section("other_income").total == (D("0"), D("2000"))


def test_pnl_omits_accounts_with_no_movement() -> None:
    pnl = profit_and_loss(ACCOUNTS, [APRIL])
    assert [r.key for r in pnl.section("other_income").rows] == []


# --- balance sheet --------------------------------------------------------------


def test_balance_sheet_balances_each_month_end() -> None:
    bs = balance_sheet(ACCOUNTS, [END_APRIL, END_MAY])
    assert bs.total("total_assets") == (D("520800"), D("563800"))
    assert bs.total("total_equity_and_liabilities") == bs.total("total_assets")
    assert bs.total("difference") == (D("0"), D("0"))
    assert _row(bs, "equity", "surplus").amounts == (D("-45000"), D("-43000"))
    assert _row(bs, "current_liabilities", "trade_payables").amounts == (D("64000"), D("5000"))
    assert _row(bs, "non_current_assets", "property_plant_equipment").amounts == (
        D("0"),
        D("40000"),
    )
    assert bs.total("total_equity") == (D("455000"), D("457000"))
    assert bs.total("total_liabilities") == (D("65800"), D("106800"))


def test_invariant_fy_net_profit_equals_movement_in_surplus() -> None:
    profit = profit_and_loss(ACCOUNTS, [_add(APRIL, MAY)]).total("net_profit")[0]
    bs = balance_sheet(ACCOUNTS, [OPENING, END_MAY])
    opening_surplus, closing_surplus = _row(bs, "equity", "surplus").amounts
    assert profit == closing_surplus - opening_surplus == D("-43000")
    assert net_profit(ACCOUNTS, _add(APRIL, MAY)) == profit


# --- cash flow --------------------------------------------------------------------


def test_cash_flow_for_may_reconciles_to_the_balance_sheet() -> None:
    cf = cash_flow(ACCOUNTS, [END_APRIL], [END_MAY])
    assert _row(cf, "operating", "net_profit").amounts == (D("2000"),)
    assert _row(cf, "operating", "trade_receivables").amounts == (D("11800"),)
    assert _row(cf, "operating", "trade_payables").amounts == (D("-59000"),)
    assert cf.section("operating").total == (D("-45200"),)
    assert cf.section("investing").total == (D("-40000"),)
    assert cf.section("financing").total == (D("100000"),)
    assert cf.total("net_change") == (D("14800"),)
    assert cf.total("opening_cash") == (D("500000"),)
    bs = balance_sheet(ACCOUNTS, [END_MAY])
    cash_row = _row(bs, "current_assets", "cash_and_equivalents")
    assert cf.total("closing_cash") == cash_row.amounts == (D("514800"),)


def test_cash_flow_fy_column_from_the_opening_balances() -> None:
    cf = cash_flow(ACCOUNTS, [OPENING], [END_MAY])
    assert cf.total("net_change") == (D("14800"),)
    assert cf.section("operating").total == (D("-45200"),)  # same as May: April had no cash


# --- ratios ---------------------------------------------------------------------------


def _ratio_map(closing, fy_opening, fytd):  # type: ignore[no-untyped-def]
    return {r.key: r.value for r in ratios(ACCOUNTS, closing, fy_opening, fytd)}


def test_ratios_as_of_end_of_may() -> None:
    got = _ratio_map(END_MAY, OPENING, _add(APRIL, MAY))
    assert got == {
        "current_ratio": D("77.03"),  # 5,23,800 / 6,800
        "quick_ratio": D("77.03"),
        "working_capital": D("517000.00"),
        "debt_equity": D("0.22"),  # 1,00,000 / 4,57,000
        "gross_margin_pct": D("50.0"),  # (10,000 − 5,000) / 10,000
        "net_margin_pct": D("-430.0"),  # −43,000 / 10,000
        "return_on_equity_pct": D("-9.0"),  # −43,000 / avg(5,00,000, 4,57,000)
    }


def test_ratios_with_no_denominator_are_null_not_numbers() -> None:
    got = _ratio_map(OPENING, {}, {})
    assert got["current_ratio"] is None  # no current liabilities
    assert got["gross_margin_pct"] is None  # no revenue
    assert got["net_margin_pct"] is None
    assert got["debt_equity"] == D("0.00")
    negative_equity = {"bank": D("100"), "software": D("600"), "loans": D("-700")}
    got = _ratio_map(negative_equity, {}, negative_equity)
    assert got["debt_equity"] is None
    assert got["return_on_equity_pct"] is None
