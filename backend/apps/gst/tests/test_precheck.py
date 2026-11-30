"""GSTR-1 pre-filing check (PROJECT_SPECS §3.2): heads vs place of supply, before export."""

from dataclasses import replace
from decimal import Decimal

from apps.gst.domain.precheck import (
    CGST_SGST_ON_INTER_STATE,
    IGST_ON_INTRA_STATE,
    POS_DIFFERS_FROM_RECIPIENT_STATE,
    SUPPLY_TYPE_MISMATCH,
    LineHeads,
    OutwardInvoice,
    precheck_gstr1,
)
from apps.gst.domain.supply import SupplyType

D = Decimal
ZERO = D("0")
# ₹10,000 taxable at 18%: intra = ₹900 CGST + ₹900 SGST; inter = ₹1,800 IGST.
INTRA_HEADS = LineHeads(igst=ZERO, cgst=D("900.00"), sgst=D("900.00"))
INTER_HEADS = LineHeads(igst=D("1800.00"), cgst=ZERO, sgst=ZERO)

INTRA_B2B = OutwardInvoice(
    invoice_id="inv-1",
    invoice_number="NX-001",
    party="Acme Widgets",
    supplier_state="27",
    pos_state="27",
    recipient_gstin_state="27",
    recorded_supply_type=SupplyType.INTRA,
    lines=(INTRA_HEADS,),
)
INTER_B2B = replace(
    INTRA_B2B,
    pos_state="29",
    recipient_gstin_state="29",
    recorded_supply_type=SupplyType.INTER,
    lines=(INTER_HEADS,),
)


def summary(invoices: list[OutwardInvoice]) -> list[tuple[str, str, str]]:
    return [(i.invoice_number, i.severity, i.code) for i in precheck_gstr1(invoices)]


def test_clean_intra_and_inter_invoices_pass() -> None:
    assert precheck_gstr1([INTRA_B2B, INTER_B2B]) == []


def test_no_invoices_no_issues() -> None:
    assert precheck_gstr1([]) == []


def test_igst_on_intra_state_supply_is_an_error_with_the_amount() -> None:
    # Maharashtra → Maharashtra but billed ₹1,800 IGST.
    bad = replace(INTRA_B2B, lines=(INTRA_HEADS, INTER_HEADS))
    (issue,) = precheck_gstr1([bad])
    assert (issue.severity, issue.code) == ("error", IGST_ON_INTRA_STATE)
    assert (issue.invoice_id, issue.invoice_number, issue.party) == (
        "inv-1",
        "NX-001",
        "Acme Widgets",
    )
    assert "₹1800.00" in issue.message and "27" in issue.message


def test_cgst_sgst_on_inter_state_supply_is_an_error_summing_both_heads() -> None:
    # Maharashtra → Karnataka but billed ₹900 CGST + ₹900 SGST.
    bad = replace(INTER_B2B, lines=(INTRA_HEADS,))
    (issue,) = precheck_gstr1([bad])
    assert (issue.severity, issue.code) == ("error", CGST_SGST_ON_INTER_STATE)
    assert "₹1800.00" in issue.message and "INTER" in issue.message


def test_cgst_sgst_on_export_and_sez_is_an_error_even_within_the_state() -> None:
    export = replace(
        INTRA_B2B,
        recipient_gstin_state="",
        pos_state="96",
        recorded_supply_type=SupplyType.EXPORT,
    )
    sez = replace(INTRA_B2B, invoice_number="NX-002", recorded_supply_type=SupplyType.SEZ)
    assert summary([export, sez]) == [
        ("NX-001", "error", CGST_SGST_ON_INTER_STATE),
        ("NX-002", "error", CGST_SGST_ON_INTER_STATE),
    ]


def test_zero_rated_export_with_no_tax_passes() -> None:
    export = replace(
        INTRA_B2B,
        recipient_gstin_state="",
        pos_state="96",
        recorded_supply_type=SupplyType.EXPORT,
        lines=(LineHeads(igst=ZERO, cgst=ZERO, sgst=ZERO),),
    )
    assert precheck_gstr1([export]) == []


def test_recorded_intra_but_place_of_supply_is_another_state() -> None:
    # Recorded intra-state, POS Karnataka, billed CGST/SGST: both type and heads are wrong.
    bad = replace(INTRA_B2B, pos_state="29", recipient_gstin_state="29")
    assert summary([bad]) == [
        ("NX-001", "error", SUPPLY_TYPE_MISMATCH),
        ("NX-001", "error", CGST_SGST_ON_INTER_STATE),
    ]
    assert "INTRA" in precheck_gstr1([bad])[0].message


def test_recorded_inter_but_place_of_supply_is_the_home_state() -> None:
    bad = replace(INTER_B2B, pos_state="27", recipient_gstin_state="27")
    assert summary([bad]) == [
        ("NX-001", "error", SUPPLY_TYPE_MISMATCH),
        ("NX-001", "error", IGST_ON_INTRA_STATE),
    ]


def test_pos_differing_from_recipient_gstin_state_is_only_a_warning() -> None:
    # Recipient registered in Karnataka, POS Maharashtra (e.g. a services override): §3.2 flags it
    # for manual confirmation rather than guessing, so it never blocks the return.
    flagged = replace(INTRA_B2B, recipient_gstin_state="29")
    (issue,) = precheck_gstr1([flagged])
    assert (issue.severity, issue.code) == ("warning", POS_DIFFERS_FROM_RECIPIENT_STATE)
    assert "29" in issue.message and "27" in issue.message


def test_unregistered_recipient_has_no_pos_warning() -> None:
    b2c = replace(INTER_B2B, recipient_gstin_state="")
    assert precheck_gstr1([b2c]) == []


def test_issues_keep_invoice_order() -> None:
    first = replace(INTER_B2B, invoice_number="NX-010", lines=(INTRA_HEADS,))
    second = replace(INTRA_B2B, invoice_number="NX-011", lines=(INTER_HEADS,))
    assert summary([first, second]) == [
        ("NX-010", "error", CGST_SGST_ON_INTER_STATE),
        ("NX-011", "error", IGST_ON_INTRA_STATE),
    ]
