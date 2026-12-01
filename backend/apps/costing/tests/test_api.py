"""Cost centres: CRUD, tagging invoices, and the per-centre margin report (PROJECT_SPECS §17)."""

from decimal import Decimal

from apps.accounts.factories import MembershipFactory
from apps.accounts.models import Role
from apps.costing.models import CostCentre
from apps.invoices.factories import InvoiceFactory
from conftest import client_for


def _sale(org, centre, taxable: str, **kw):  # type: ignore[no-untyped-def]
    tax = (Decimal(taxable) * Decimal("0.09")).quantize(Decimal("0.01"))
    return InvoiceFactory(
        org=org,
        direction="outward",
        cost_centre=centre,
        taxable_value=Decimal(taxable),
        cgst=tax,
        sgst=tax,
        total=Decimal(taxable) + 2 * tax,
        **{"status": "confirmed", **kw},
    )


def _bill(org, centre, taxable: str, *, itc: bool = True, **kw):  # type: ignore[no-untyped-def]
    tax = (Decimal(taxable) * Decimal("0.09")).quantize(Decimal("0.01"))
    return InvoiceFactory(
        org=org,
        direction="inward",
        status="confirmed",
        cost_centre=centre,
        itc_eligible=itc,  # noqa: E501
        itc_blocked_reason="" if itc else "17(5) food",
        taxable_value=Decimal(taxable),
        cgst=tax,
        sgst=tax,
        total=Decimal(taxable) + 2 * tax,
        **kw,
    )


def test_create_list_and_reject_duplicate_names(client_a) -> None:  # type: ignore[no-untyped-def]
    r = client_a.post(
        "/api/cost-centres/", {"name": "Plant A — Pune", "kind": "site"}, format="json"
    )
    assert r.status_code == 201, r.json()
    assert (
        client_a.post("/api/cost-centres/", {"name": "Plant A — Pune"}, format="json").status_code
        == 400
    )
    names = [c["name"] for c in client_a.get("/api/cost-centres/").json()["results"]]
    assert names == ["Plant A — Pune"]


def test_viewer_cannot_create(viewer_client) -> None:  # type: ignore[no-untyped-def]
    assert viewer_client.post("/api/cost-centres/", {"name": "X"}, format="json").status_code == 403


def test_tag_an_invoice_and_refuse_another_orgs_centre(org_a, org_b, client_a) -> None:  # type: ignore[no-untyped-def]
    mine = CostCentre.objects.create(org=org_a.org, name="Project Tata")
    theirs = CostCentre.objects.create(org=org_b.org, name="Not yours")
    inv = InvoiceFactory(org=org_a.org)

    r = client_a.patch(f"/api/invoices/{inv.id}/", {"cost_centre": str(mine.id)}, format="json")
    assert r.status_code == 200, r.json()
    assert r.json()["cost_centre"] == str(mine.id)
    assert r.json()["cost_centre_name"] == "Project Tata"

    r = client_a.patch(f"/api/invoices/{inv.id}/", {"cost_centre": str(theirs.id)}, format="json")
    assert r.status_code == 400


def test_report_revenue_cost_margin_per_centre(org_a, org_b, client_a) -> None:  # type: ignore[no-untyped-def]
    org = org_a.org
    tata = CostCentre.objects.create(org=org, name="Project Tata", kind="project")
    plant = CostCentre.objects.create(org=org, name="Plant A", kind="site")
    _sale(org, tata, "100000.00")
    _bill(org, tata, "50000.00")  # ITC claimable → cost 50,000
    _bill(org, tata, "10000.00", itc=False)  # blocked → cost 10,000 + 1,800 GST
    _bill(org, plant, "20000.00")
    _sale(org, None, "5000.00")  # untagged
    _sale(org, tata, "99999.00", status="needs_review")  # pending — excluded, counted
    _sale(org_b.org, None, "777777.00")  # other tenant

    body = client_a.get("/api/reports/cost-centres?fy=2026-27").json()
    rows = {r["name"]: r for r in body["rows"]}

    assert rows["Project Tata"]["revenue"] == "100000.00"
    assert rows["Project Tata"]["cost"] == "61800.00"
    assert rows["Project Tata"]["margin"] == "38200.00"
    assert rows["Project Tata"]["margin_pct"] == "38.2"
    assert rows["Plant A"]["revenue"] == "0.00"
    assert rows["Plant A"]["margin"] == "-20000.00"
    assert rows["Plant A"]["margin_pct"] is None
    assert rows["Untagged"]["revenue"] == "5000.00"
    assert body["totals"]["revenue"] == "105000.00"
    assert body["totals"]["cost"] == "81800.00"
    assert body["meta"]["pending_count"] == 1
    assert body["meta"]["basis"] == "accrual"


def test_client_role_reads_the_report_but_cannot_manage_centres(org_a) -> None:  # type: ignore[no-untyped-def]
    portal = client_for(MembershipFactory(org=org_a.org, role=Role.CLIENT))
    assert portal.get("/api/reports/cost-centres").status_code == 200
    assert portal.post("/api/cost-centres/", {"name": "X"}, format="json").status_code == 403
