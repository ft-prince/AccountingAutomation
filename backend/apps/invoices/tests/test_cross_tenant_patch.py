"""§12 tenancy: an invoice PATCH must not reference another org's party."""

from apps.invoices.factories import InvoiceFactory
from apps.parties.factories import PartyFactory


def test_patch_refuses_a_party_from_another_org(org_a, org_b, client_a) -> None:  # type: ignore[no-untyped-def]
    inv = InvoiceFactory(org=org_a.org)
    foreign = PartyFactory(org=org_b.org)

    r = client_a.patch(f"/api/invoices/{inv.id}/", {"party": str(foreign.id)}, format="json")

    assert r.status_code == 400
    inv.refresh_from_db()
    assert inv.party.org_id == org_a.org.id
