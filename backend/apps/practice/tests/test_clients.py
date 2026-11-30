"""§16.3 practice dashboard: one row per client org where the caller is owner or accountant."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.factories import GSTINProfileFactory, MembershipFactory
from apps.accounts.models import GSTINProfile, Organization, OrgMembership, Role
from apps.invoices.factories import InvoiceFactory
from apps.practice.factories import ActionItemFactory
from apps.practice.models import ActionItemStatus
from apps.reporting.services import next_return_due
from conftest import client_for

pytestmark = pytest.mark.django_db

URL = "/api/practice/clients"


@pytest.fixture
def ca(org_a):  # type: ignore[no-untyped-def]
    """org_a.user is owner of their own firm; make them accountant of one client org too."""
    client_org = MembershipFactory(user=org_a.user, role=Role.ACCOUNTANT).org
    return org_a, client_org


def _confirmed(org: Organization, direction: str, total: str, paid: str = "0") -> None:
    InvoiceFactory(
        org=org,
        direction=direction,
        status="confirmed",
        total=Decimal(total),
        amount_paid=Decimal(paid),
        payment_status={"0": "unpaid", total: "paid"}.get(paid, "partial"),
    )


def test_lists_only_owner_or_accountant_orgs(ca) -> None:  # type: ignore[no-untyped-def]
    firm, client_org = ca
    MembershipFactory(user=firm.user, role=Role.VIEWER)
    MembershipFactory(user=firm.user, role=Role.CLIENT)
    rows = client_for(firm).get(URL).json()
    assert sorted(r["id"] for r in rows) == sorted([str(firm.org_id), str(client_org.id)])
    assert {r["role"] for r in rows} == {"owner", "accountant"}


def test_row_metrics(ca) -> None:  # type: ignore[no-untyped-def]
    firm, org = ca
    GSTINProfileFactory(org=org, gstin="27AAPFU0939F1ZV")
    InvoiceFactory(org=org)  # needs_review
    InvoiceFactory(org=org)  # needs_review
    _confirmed(org, "outward", "1000.00", paid="250.50")
    _confirmed(org, "inward", "300.00")
    _confirmed(org, "outward", "99.00", paid="99.00")
    yesterday = date.today() - timedelta(days=1)
    ActionItemFactory(org=org, due_date=yesterday)
    ActionItemFactory(org=org)
    ActionItemFactory(org=org, due_date=yesterday, status=ActionItemStatus.DONE)

    rows = {r["id"]: r for r in client_for(firm).get(URL).json()}
    row = rows[str(org.id)]
    assert row["gstins"] == ["27AAPFU0939F1ZV"]
    assert row["invoices_awaiting_review"] == 2
    assert row["receivables"] == "749.50"
    assert row["payables"] == "300.00"
    assert row["open_action_items"] == 2
    assert row["overdue_action_items"] == 1
    assert row["next_gst_due"] == next_return_due(date.today())

    empty = rows[str(firm.org_id)]
    assert empty["receivables"] == "0.00" and empty["payables"] == "0.00"
    assert empty["invoices_awaiting_review"] == 0 and empty["open_action_items"] == 0
    assert empty["next_gst_due"] is None  # no GSTIN, no GST return


def test_query_count_does_not_grow_with_clients(ca) -> None:  # type: ignore[no-untyped-def]
    firm, _ = ca
    c = client_for(firm)
    c.get(URL)  # warm session/middleware
    with CaptureQueriesContext(connection) as few:
        c.get(URL)
    for i in range(4):
        org = MembershipFactory(user=firm.user, role=Role.ACCOUNTANT).org
        GSTINProfileFactory(org=org, gstin=f"27AAAAA000{i}A1Z5")
        InvoiceFactory(org=org)
        ActionItemFactory(org=org)
    with CaptureQueriesContext(connection) as many:
        assert len(c.get(URL).json()) == 6
    assert len(many) == len(few)


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 11, 5), {"return": "GSTR-1", "period": "2026-10", "due": "2026-11-11"}),
        (date(2026, 11, 11), {"return": "GSTR-1", "period": "2026-10", "due": "2026-11-11"}),
        (date(2026, 11, 15), {"return": "GSTR-3B", "period": "2026-10", "due": "2026-11-20"}),
        (date(2026, 11, 30), {"return": "GSTR-1", "period": "2026-11", "due": "2026-12-11"}),
    ],
)
def test_next_return_due(today: date, expected: dict[str, str]) -> None:
    assert next_return_due(today) == expected


def test_create_client_org_with_gstin_and_client_invite(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    r = client_a.post(
        URL,
        {
            "name": "Acme Traders",
            "legal_name": "Acme Traders Pvt Ltd",
            "pan": "aapfu0939f",
            "gstin": "27AAPFU0939F1ZV",
            "client_email": "owner@acme.example",
        },
        format="json",
    )
    assert r.status_code == 201, r.json()
    org = Organization.objects.get(pk=r.json()["id"])
    assert org.legal_name == "Acme Traders Pvt Ltd" and org.pan == "AAPFU0939F"
    me = OrgMembership.objects.get(org=org, user=org_a.user)
    assert me.role == Role.OWNER  # CA must be able to invite client users and edit settings
    invited = OrgMembership.objects.get(org=org, user__email="owner@acme.example")
    assert invited.role == Role.CLIENT
    g = GSTINProfile.objects.get(org=org)
    assert g.is_default and g.state_code == "27"
    assert r.json()["gstins"] == ["27AAPFU0939F1ZV"]


def test_create_minimal_client(client_a) -> None:  # type: ignore[no-untyped-def]
    r = client_a.post(URL, {"name": "Solo"}, format="json")
    assert r.status_code == 201, r.json()
    org = Organization.objects.get(pk=r.json()["id"])
    assert OrgMembership.objects.filter(org=org).count() == 1


def test_invalid_gstin_creates_nothing(client_a) -> None:  # type: ignore[no-untyped-def]
    before = Organization.objects.count()
    r = client_a.post(URL, {"name": "Bad", "gstin": "27AAPFU0939F1ZX"}, format="json")
    assert r.status_code == 400
    assert Organization.objects.count() == before


def test_taken_gstin_creates_nothing(client_a, org_b) -> None:  # type: ignore[no-untyped-def]
    GSTINProfileFactory(org=org_b.org, gstin="27AAPFU0939F1ZV")
    before = Organization.objects.count()
    r = client_a.post(URL, {"name": "Dup", "gstin": "27AAPFU0939F1ZV"}, format="json")
    assert r.status_code == 400
    assert Organization.objects.count() == before


def test_name_required(client_a) -> None:  # type: ignore[no-untyped-def]
    assert client_a.post(URL, {}, format="json").status_code == 400


@pytest.mark.parametrize("role", [Role.VIEWER, Role.REVIEWER, Role.CLIENT])
def test_only_owner_or_accountant_somewhere_can_create(role: str) -> None:
    c = client_for(MembershipFactory(role=role))
    assert c.post(URL, {"name": "X"}, format="json").status_code == 403
    assert c.get(URL).json() == []


def test_user_without_org_cannot_create() -> None:
    from rest_framework.test import APIClient

    from apps.accounts.factories import UserFactory

    c = APIClient()
    c.force_login(UserFactory())
    assert c.post(URL, {"name": "X"}, format="json").status_code == 403
