"""GSTR-1 pre-filing check over exactly the invoices the GSTR-1 export files (§3.2, §7.1):
confirmed outward invoices of the period for the default GSTIN, with the same place-of-supply
fallback and the same per-line items the export writes."""

from typing import Any

from apps.accounts.models import GSTINProfile
from apps.gst.domain.precheck import LineHeads, OutwardInvoice, PrecheckIssue, precheck_gstr1
from apps.gst.domain.supply import SupplyType
from apps.gst.exports.common import confirmed_invoices, default_profile, period_month
from apps.gst.exports.gstr1 import invoice_items, pos_for
from apps.invoices.models import Direction, Invoice

GSTIN_STATE_LENGTH = 2


def _to_domain(inv: Invoice, profile: GSTINProfile) -> OutwardInvoice:
    return OutwardInvoice(
        invoice_id=str(inv.pk),
        invoice_number=inv.invoice_number,
        party=str(inv.party),
        supplier_state=profile.state_code,
        pos_state=pos_for(inv, profile),
        recipient_gstin_state=(inv.party.gstin or "")[:GSTIN_STATE_LENGTH],
        recorded_supply_type=SupplyType(inv.supply_type.upper()),
        lines=tuple(
            LineHeads(igst=it.iamt, cgst=it.camt, sgst=it.samt) for it in invoice_items(inv)
        ),
    )


def _row(issue: PrecheckIssue) -> dict[str, str]:
    return {
        "invoice_id": issue.invoice_id,
        "invoice_number": issue.invoice_number,
        "party": issue.party,
        "code": issue.code,
        "message": issue.message,
    }


def gstr1_precheck(org: Any, period: str) -> dict[str, Any]:
    """{period, invoice_count, errors, warnings}. Raises ExportError on a bad period / no GSTIN."""
    profile = default_profile(org)
    invoices = list(
        confirmed_invoices(org, profile, period_month(period)).filter(direction=Direction.OUTWARD)
    )
    issues = precheck_gstr1([_to_domain(inv, profile) for inv in invoices])
    return {
        "period": period,
        "invoice_count": len(invoices),
        "errors": [_row(i) for i in issues if i.severity == "error"],
        "warnings": [_row(i) for i in issues if i.severity == "warning"],
    }
