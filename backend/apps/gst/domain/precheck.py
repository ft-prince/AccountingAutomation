"""GSTR-1 pre-filing check (PROJECT_SPECS §3.2).

Before a return is exported, every outward invoice's tax heads must agree with the supply type
its place of supply implies: CGST + SGST for intra-state, IGST alone for inter-state, export and
SEZ. Errors block the export. A place of supply that differs from the registered recipient's
GSTIN state is only a warning: it is right for goods to match, but §3.2 service overrides
(immovable property, transport, events) legitimately differ and need a human to confirm.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from apps.gst.domain.supply import SupplyType, determine_supply_type

Severity = Literal["error", "warning"]

SUPPLY_TYPE_MISMATCH = "SUPPLY_TYPE_MISMATCH"
IGST_ON_INTRA_STATE = "IGST_ON_INTRA_STATE"
CGST_SGST_ON_INTER_STATE = "CGST_SGST_ON_INTER_STATE"
POS_DIFFERS_FROM_RECIPIENT_STATE = "POS_DIFFERS_FROM_RECIPIENT_STATE"

ZERO = Decimal("0")


@dataclass(frozen=True)
class LineHeads:
    igst: Decimal
    cgst: Decimal
    sgst: Decimal


@dataclass(frozen=True)
class OutwardInvoice:
    invoice_id: str
    invoice_number: str
    party: str
    supplier_state: str
    pos_state: str
    recipient_gstin_state: str  # "" when the recipient is unregistered
    recorded_supply_type: SupplyType
    lines: tuple[LineHeads, ...]


@dataclass(frozen=True)
class PrecheckIssue:
    invoice_id: str
    invoice_number: str
    party: str
    severity: Severity
    code: str
    message: str


def precheck_gstr1(invoices: list[OutwardInvoice]) -> list[PrecheckIssue]:
    """Issues in invoice order; within an invoice: supply type, heads, then place of supply."""
    return [issue for inv in invoices for issue in _invoice_issues(inv)]


def _invoice_issues(inv: OutwardInvoice) -> list[PrecheckIssue]:
    recorded = inv.recorded_supply_type
    derived = determine_supply_type(
        inv.supplier_state,
        inv.pos_state,
        is_export=recorded is SupplyType.EXPORT,
        is_sez=recorded is SupplyType.SEZ,
        is_import=recorded is SupplyType.IMPORT,
    )
    route = f"supplier state {inv.supplier_state}, place of supply {inv.pos_state}"
    found: list[tuple[Severity, str, str]] = []
    if derived is not recorded:
        found.append(
            (
                "error",
                SUPPLY_TYPE_MISMATCH,
                f"Recorded as {recorded.name} but {route} makes it {derived.name}",
            )
        )
    igst = sum((line.igst for line in inv.lines), ZERO)
    cgst_sgst = sum((line.cgst + line.sgst for line in inv.lines), ZERO)
    if derived is SupplyType.INTRA and igst > ZERO:
        found.append(
            (
                "error",
                IGST_ON_INTRA_STATE,
                f"IGST ₹{igst} charged on an intra-state supply ({route}); "
                "intra-state supplies take CGST + SGST",
            )
        )
    if derived.uses_igst and cgst_sgst > ZERO:
        found.append(
            (
                "error",
                CGST_SGST_ON_INTER_STATE,
                f"CGST + SGST ₹{cgst_sgst} charged on a {derived.name} supply ({route}); "
                "it takes IGST only",
            )
        )
    if inv.recipient_gstin_state and inv.recipient_gstin_state != inv.pos_state:
        found.append(
            (
                "warning",
                POS_DIFFERS_FROM_RECIPIENT_STATE,
                f"Place of supply {inv.pos_state} differs from the recipient GSTIN's state "
                f"{inv.recipient_gstin_state}. For goods it should be the recipient's state; "
                "confirm a services override manually",
            )
        )
    return [
        PrecheckIssue(inv.invoice_id, inv.invoice_number, inv.party, severity, code, message)
        for severity, code, message in found
    ]
