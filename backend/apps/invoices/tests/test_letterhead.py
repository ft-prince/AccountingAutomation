"""Invoice document blocks (PROJECT_SPECS §9): seller, bill-to, ship-to, place of supply."""

from decimal import Decimal

from apps.accounts.factories import GSTINProfileFactory
from apps.invoices.factories import InvoiceFactory
from apps.parties.factories import PartyFactory


def _org_letterhead(org) -> None:  # type: ignore[no-untyped-def]
    org.legal_name = "Renata Envirocom Private Limited"
    org.address = "BE-22, Shalimar Bagh\nDelhi 110088"
    org.phone = "011-4000000"
    org.email = "accounts@example.com"
    org.website = "https://example.com"
    org.udyam_no = "UDYAM-DL-06-0000001"
    org.invoice_terms = "GST extra. 50% payment in advance."
    org.save()


def test_outward_invoice_seller_is_the_org_and_buyer_is_the_party(org_a, client_a) -> None:  # type: ignore[no-untyped-def]
    org = org_a.org
    _org_letterhead(org)
    gstin = GSTINProfileFactory(org=org, gstin="07AAECR9061P1ZP", state_code="07")
    party = PartyFactory(
        org=org,
        legal_name="Interface Micro Systems",
        gstin="06AAAFI2489M1Z2",
        state_code="06",
        billing_address="Plot 340-342, Phase-2, Sector 20\nGurgaon 122016",
        shipping_address="Plot 519, Phase-3, Sector 20\nGurgaon 122016",
    )
    inv = InvoiceFactory(
        org=org,
        party=party,
        direction="outward",
        gstin_profile=gstin,
        supply_type="inter",
        place_of_supply_state_code="06",
        cgst=Decimal("0"),
        sgst=Decimal("0"),
        igst=Decimal("1800.00"),
    )

    lh = client_a.get(f"/api/invoices/{inv.id}/").json()["letterhead"]

    assert lh["seller"]["name"] == "Renata Envirocom Private Limited"
    assert lh["seller"]["gstin"] == "07AAECR9061P1ZP"
    assert lh["seller"]["address"].startswith("BE-22")
    assert lh["seller"]["udyam_no"] == "UDYAM-DL-06-0000001"
    assert lh["bill_to"] == {
        "name": "Interface Micro Systems",
        "address": "Plot 340-342, Phase-2, Sector 20\nGurgaon 122016",
        "gstin": "06AAAFI2489M1Z2",
        "state": "Haryana (06)",
        "phone": "",
        "email": "",
        "website": "",
        "udyam_no": "",
    }
    assert lh["ship_to"]["address"].startswith("Plot 519")
    assert lh["place_of_supply"] == "Haryana (06)"
    assert lh["terms"] == "GST extra. 50% payment in advance."


def test_ship_to_falls_back_to_billing_address(org_a, client_a) -> None:  # type: ignore[no-untyped-def]
    party = PartyFactory(org=org_a.org, billing_address="Only billing", shipping_address="")
    inv = InvoiceFactory(org=org_a.org, party=party, direction="outward")

    lh = client_a.get(f"/api/invoices/{inv.id}/").json()["letterhead"]

    assert lh["ship_to"]["address"] == "Only billing"


def test_inward_invoice_seller_is_the_vendor(org_a, client_a) -> None:  # type: ignore[no-untyped-def]
    org = org_a.org
    _org_letterhead(org)
    vendor = PartyFactory(
        org=org, legal_name="Acme Fuels", gstin=None, state_code="", billing_address=""
    )
    inv = InvoiceFactory(org=org, party=vendor, direction="inward", place_of_supply_state_code="")

    lh = client_a.get(f"/api/invoices/{inv.id}/").json()["letterhead"]

    assert lh["seller"]["name"] == "Acme Fuels"
    assert lh["seller"]["gstin"] == ""
    assert lh["bill_to"]["name"] == "Renata Envirocom Private Limited"
    assert lh["place_of_supply"] == ""
    assert lh["terms"] == ""  # our terms never go on a vendor's bill
