"""§15.4 posting rules with real rupee numbers. Pure — no database."""

from decimal import Decimal

import pytest

from apps.ledger.domain.chart import (
    GROUP_BY_KEY,
    SEED_ACCOUNTS,
    SEED_BY_KEY,
    Nature,
    category_group,
)
from apps.ledger.domain.posting import (
    InvoiceFacts,
    InvoiceLineFacts,
    OpeningRow,
    Posting,
    PostingError,
    Ref,
    TaxHeads,
    UnbalancedEntryError,
    bank,
    cash_ledger,
    category,
    consolidate,
    invoice_postings,
    opening_postings,
    payable,
    payment_postings,
    receivable,
    reverse,
    system,
)

D = Decimal
PARTY = "p-1"


def _heads(cgst: str = "0", sgst: str = "0", igst: str = "0", cess: str = "0") -> TaxHeads:
    return TaxHeads(D(cgst), D(sgst), D(igst), D(cess))


def _line(
    taxable: str, heads: TaxHeads, cat: str | None = None, cat_itc: bool = True
) -> InvoiceLineFacts:
    return InvoiceLineFacts(D(taxable), heads, cat, cat_itc)


def _inv(
    direction: str,
    total: str,
    lines: list[InvoiceLineFacts],
    *,
    round_off: str = "0",
    rcm: bool = False,
    itc: bool = True,
) -> InvoiceFacts:
    return InvoiceFacts(direction, PARTY, rcm, itc, D(total), D(round_off), tuple(lines))


def _as_dict(postings: tuple[Posting, ...]) -> dict[Ref, tuple[Decimal, Decimal]]:
    return {p.ref: (p.debit, p.credit) for p in postings}


# --- chart -------------------------------------------------------------------


def test_every_seed_account_sits_in_a_known_group_with_a_unique_code() -> None:
    assert all(s.group in GROUP_BY_KEY for s in SEED_ACCOUNTS)
    assert len({s.code for s in SEED_ACCOUNTS}) == len(SEED_ACCOUNTS)
    assert SEED_BY_KEY["sales"].code == "4100"


def test_cogs_categories_are_direct_expenses_others_are_not() -> None:
    cogs = frozenset({"Hardware & Equipment"})
    assert category_group("Hardware & Equipment", cogs) == "direct_expenses"
    assert category_group("Rent", cogs) == "other_expenses"


# --- G1 outward --------------------------------------------------------------


def test_outward_intra_10000_at_18_percent() -> None:
    inv = _inv("outward", "11800", [_line("10000", _heads("900", "900"))])
    assert _as_dict(invoice_postings(inv)) == {
        receivable(PARTY): (D("11800"), D("0")),
        system("sales"): (D("0"), D("10000")),
        system("output_cgst"): (D("0"), D("900")),
        system("output_sgst"): (D("0"), D("900")),
    }


def test_outward_positive_round_off_is_credited_to_round_off() -> None:
    # 1,234.50 @ 18% intra: 111.11 + 111.11 → 1,456.72 → invoice 1,457.00, round_off +0.28
    inv = _inv("outward", "1457", [_line("1234.50", _heads("111.11", "111.11"))], round_off="0.28")
    got = _as_dict(invoice_postings(inv))
    assert got[receivable(PARTY)] == (D("1457"), D("0"))
    assert got[system("round_off")] == (D("0"), D("0.28"))


def test_outward_negative_round_off_is_debited() -> None:
    # 1,000.30 IGST 18% = 180.05 → 1,180.35 → 1,180.00, round_off −0.35
    inv = _inv("outward", "1180", [_line("1000.30", _heads(igst="180.05"))], round_off="-0.35")
    got = _as_dict(invoice_postings(inv))
    assert got[system("round_off")] == (D("0.35"), D("0"))
    assert got[system("output_igst")] == (D("0"), D("180.05"))


def test_outward_reverse_charge_posts_no_output_tax_and_bills_taxable_only() -> None:
    inv = _inv("outward", "10500", [_line("10000", _heads(igst="500"))], rcm=True)
    assert _as_dict(invoice_postings(inv)) == {
        receivable(PARTY): (D("10000"), D("0")),
        system("sales"): (D("0"), D("10000")),
    }


# --- G2 inward ---------------------------------------------------------------


def test_inward_claims_itc_on_eligible_line_and_capitalises_blocked_line() -> None:
    # Software 50,000 @18% intra (claimable) + Meals 2,000 @5% intra (17(5) blocked)
    inv = _inv(
        "inward",
        "61100",
        [
            _line("50000", _heads("4500", "4500"), "software"),
            _line("2000", _heads("50", "50"), "meals", cat_itc=False),
        ],
    )
    assert _as_dict(invoice_postings(inv)) == {
        category("software"): (D("50000"), D("0")),
        category("meals"): (D("2100"), D("0")),
        system("input_cgst"): (D("4500"), D("0")),
        system("input_sgst"): (D("4500"), D("0")),
        payable(PARTY): (D("0"), D("61100")),
    }


def test_inward_invoice_marked_ineligible_capitalises_all_tax() -> None:
    inv = _inv("inward", "11800", [_line("10000", _heads("900", "900"), "rent")], itc=False)
    assert _as_dict(invoice_postings(inv)) == {
        category("rent"): (D("11800"), D("0")),
        payable(PARTY): (D("0"), D("11800")),
    }


def test_inward_line_without_category_goes_to_uncategorised_and_cess_is_claimed() -> None:
    inv = _inv("inward", "1300", [_line("1000", _heads(igst="280", cess="20"))])
    got = _as_dict(invoice_postings(inv))
    assert got[system("uncategorised")] == (D("1000"), D("0"))
    assert got[system("input_cess")] == (D("20"), D("0"))


def test_inward_reverse_charge_books_liability_and_claims_input() -> None:
    # GTA freight 10,000 under RCM, IGST 5% = 500
    inv = _inv("inward", "10500", [_line("10000", _heads(igst="500"), "freight")], rcm=True)
    assert _as_dict(invoice_postings(inv)) == {
        category("freight"): (D("10000"), D("0")),
        system("input_igst"): (D("500"), D("0")),
        system("output_igst"): (D("0"), D("500")),
        payable(PARTY): (D("0"), D("10000")),
    }


def test_inward_reverse_charge_on_blocked_line_capitalises_the_tax() -> None:
    inv = _inv(
        "inward", "1050", [_line("1000", _heads(igst="50"), "meals", cat_itc=False)], rcm=True
    )
    assert _as_dict(invoice_postings(inv)) == {
        category("meals"): (D("1050"), D("0")),
        system("output_igst"): (D("0"), D("50")),
        payable(PARTY): (D("0"), D("1000")),
    }


def test_inward_round_off_signs_mirror_outward() -> None:
    up = _inv("inward", "1457", [_line("1234.50", _heads("111.11", "111.11"))], round_off="0.28")
    down = _inv("inward", "1180", [_line("1000.30", _heads(igst="180.05"))], round_off="-0.35")
    assert _as_dict(invoice_postings(up))[system("round_off")] == (D("0.28"), D("0"))
    assert _as_dict(invoice_postings(down))[system("round_off")] == (D("0"), D("0.35"))


def test_a_total_that_does_not_match_the_lines_is_refused_with_the_difference() -> None:
    inv = _inv("outward", "11801", [_line("10000", _heads("900", "900"))])
    with pytest.raises(UnbalancedEntryError) as exc:
        invoice_postings(inv)
    assert exc.value.difference == D("1")
    assert "1" in str(exc.value)


def test_unknown_direction_is_refused() -> None:
    with pytest.raises(PostingError):
        invoice_postings(_inv("sideways", "0", []))


def test_zero_invoice_posts_nothing() -> None:
    assert invoice_postings(_inv("outward", "0", [_line("0", _heads())])) == ()


# --- G3 / G4 payments ---------------------------------------------------------


def test_payment_received_debits_cash_ledger_credits_customer() -> None:
    got = payment_postings("received", D("11800"), PARTY, bank("b-1"))
    assert _as_dict(got) == {
        bank("b-1"): (D("11800"), D("0")),
        receivable(PARTY): (D("0"), D("11800")),
    }


def test_payment_made_without_party_hits_sundry_creditors() -> None:
    got = payment_postings("made", D("59000"), None, system("cash"))
    assert _as_dict(got) == {
        system("sundry_creditors"): (D("59000"), D("0")),
        system("cash"): (D("0"), D("59000")),
    }


def test_payment_received_without_party_hits_sundry_debtors_and_made_with_party_hits_payable() -> (
    None
):
    assert receivable(PARTY) not in _as_dict(
        payment_postings("received", D("1"), None, system("cash"))
    )
    assert system("sundry_debtors") in _as_dict(
        payment_postings("received", D("1"), None, system("cash"))
    )
    assert payable(PARTY) in _as_dict(payment_postings("made", D("1"), PARTY, system("cash")))


def test_unknown_payment_direction_is_refused() -> None:
    with pytest.raises(PostingError):
        payment_postings("sideways", D("1"), PARTY, system("cash"))


def test_cash_ledger_prefers_bank_then_cash_then_unassigned() -> None:
    assert cash_ledger("b-9", "cash") == bank("b-9")
    assert cash_ledger(None, "cash") == system("cash")
    assert cash_ledger(None, "neft") == system("bank_unassigned")


# --- G6 opening balances -------------------------------------------------------


def _row(ref: Ref, nature: Nature, dr: str, cr: str, n: int = 1) -> OpeningRow:
    return OpeningRow(n, ref, nature, D(dr), D(cr))


def test_opening_balances_that_balance_are_posted() -> None:
    got = opening_postings(
        [
            _row(system("cash"), Nature.ASSET, "500000", "0", 1),
            _row(system("capital"), Nature.EQUITY, "0", "500000", 2),
        ]
    )
    assert _as_dict(got) == {
        system("cash"): (D("500000"), D("0")),
        system("capital"): (D("0"), D("500000")),
    }


def test_opening_balances_out_by_250_name_the_difference() -> None:
    with pytest.raises(UnbalancedEntryError) as exc:
        opening_postings(
            [
                _row(system("cash"), Nature.ASSET, "500250", "0"),
                _row(system("capital"), Nature.EQUITY, "0", "500000", 2),
            ]
        )
    assert exc.value.difference == D("250")
    assert "debits exceed credits by 250" in str(exc.value)


@pytest.mark.parametrize(
    ("nature", "dr", "cr", "message"),
    [
        (Nature.INCOME, "10", "0", "row 1: Sales is income"),
        (Nature.ASSET, "10", "10", "row 1: both debit and credit"),
        (Nature.ASSET, "-10", "0", "row 1: negative amount"),
    ],
)
def test_opening_rows_are_validated(nature: Nature, dr: str, cr: str, message: str) -> None:
    with pytest.raises(PostingError, match=message):
        opening_postings([OpeningRow(1, system("sales"), nature, D(dr), D(cr), "Sales")])


# --- helpers ------------------------------------------------------------------------


def test_consolidate_nets_the_same_ledger_and_drops_zeros() -> None:
    got = consolidate(
        [
            (system("cash"), D("100")),
            (system("cash"), D("-30")),
            (system("sales"), D("-70")),
            (system("round_off"), D("0")),
        ]
    )
    assert got == (
        Posting(system("cash"), D("70"), D("0")),
        Posting(system("sales"), D("0"), D("70")),
    )


def test_reverse_swaps_sides() -> None:
    p = (Posting(system("cash"), D("70"), D("0")), Posting(system("sales"), D("0"), D("70")))
    assert reverse(p) == (
        Posting(system("cash"), D("0"), D("70")),
        Posting(system("sales"), D("70"), D("0")),
    )


def test_credits_exceeding_debits_are_named() -> None:
    with pytest.raises(UnbalancedEntryError, match="credits exceed debits by 5"):
        consolidate([(system("cash"), D("10")), (system("sales"), D("-15"))])
