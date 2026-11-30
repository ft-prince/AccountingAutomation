"""Seller / Bill to / Ship to blocks for the invoice document (PROJECT_SPECS §9 invoice layout).

Outward: we are the seller, the party is billed. Inward: the vendor is the seller, we are billed.
"""

from typing import Any

from apps.accounts.models import GSTINProfile, Organization
from apps.gst.domain.state_codes import get_state
from apps.invoices.models import Invoice
from apps.parties.models import Party


def state_label(code: str | None) -> str:
    state = get_state(code) if code else None
    return f"{state.name} ({state.code})" if state else ""


def _block(
    name: str, address: str, gstin: str | None, state_code: str | None, **contact: str
) -> dict[str, str]:
    return {
        "name": name,
        "address": address,
        "gstin": gstin or "",
        "state": state_label(state_code),
        "phone": contact.get("phone", ""),
        "email": contact.get("email", ""),
        "website": contact.get("website", ""),
        "udyam_no": contact.get("udyam_no", ""),
    }


def _org_block(org: Organization, profile: GSTINProfile | None) -> dict[str, str]:
    profile = profile or GSTINProfile.objects.filter(org=org, is_default=True).first()
    return _block(
        org.legal_name or org.name,
        org.address,
        profile.gstin if profile else "",
        profile.state_code if profile else "",
        phone=org.phone,
        email=org.email,
        website=org.website,
        udyam_no=org.udyam_no,
    )


def _party_block(party: Party, address: str) -> dict[str, str]:
    return _block(
        party.legal_name, address, party.gstin, party.state_code, email=party.primary_email
    )


def letterhead_for(invoice: Invoice) -> dict[str, Any]:
    org, party = invoice.org, invoice.party
    ours = _org_block(org, invoice.gstin_profile)
    if invoice.direction == "outward":
        seller = ours
        bill_to = _party_block(party, party.billing_address)
        ship_to = _party_block(party, party.shipping_address or party.billing_address)
        terms = org.invoice_terms
    else:
        seller = _party_block(party, party.billing_address)
        bill_to = ship_to = ours
        terms = ""
    return {
        "seller": seller,
        "bill_to": bill_to,
        "ship_to": ship_to,
        "place_of_supply": state_label(invoice.place_of_supply_state_code),
        "terms": terms,
    }
