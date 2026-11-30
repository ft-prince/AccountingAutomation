"""§16.2 action items: CA creates, client completes and comments; everyone in the org lists."""

from datetime import date, timedelta

import pytest

from apps.accounts.factories import MembershipFactory
from apps.accounts.models import Role
from apps.core.audit import AuditEvent
from apps.practice.factories import ActionItemFactory
from apps.practice.models import ActionItem, ActionItemStatus
from conftest import client_for

pytestmark = pytest.mark.django_db

URL = "/api/practice/action-items/"


@pytest.fixture
def accountant(org_a):  # type: ignore[no-untyped-def]
    return client_for(MembershipFactory(org=org_a.org, role=Role.ACCOUNTANT))


def test_accountant_creates_item(accountant, org_a) -> None:  # type: ignore[no-untyped-def]
    r = accountant.post(
        URL,
        {
            "title": "Upload Oct HDFC statement",
            "kind": "document_request",
            "due_date": "2026-11-10",
        },
        format="json",
    )
    assert r.status_code == 201, r.json()
    body = r.json()
    assert body["status"] == "open" and body["kind"] == "document_request"
    item = ActionItem.objects.get(pk=body["id"])
    assert item.org_id == org_a.org_id and item.created_by is not None


def test_status_is_not_writable_by_patch(accountant, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    r = accountant.patch(f"{URL}{item.id}/", {"status": "done", "title": "New"}, format="json")
    assert r.status_code == 200
    item.refresh_from_db()
    assert item.title == "New" and item.status == ActionItemStatus.OPEN


def test_client_lists_only_own_org(portal_client, org_a, org_b) -> None:  # type: ignore[no-untyped-def]
    mine = ActionItemFactory(org=org_a.org)
    ActionItemFactory(org=org_b.org)
    ids = [r["id"] for r in portal_client.get(URL).json()["results"]]
    assert ids == [str(mine.id)]


def test_status_filter_and_overdue_flag(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    yesterday = date.today() - timedelta(days=1)
    late = ActionItemFactory(org=org_a.org, due_date=yesterday)
    ActionItemFactory(org=org_a.org, due_date=yesterday, status=ActionItemStatus.DONE)
    rows = client_a.get(f"{URL}?status=open").json()["results"]
    assert [(r["id"], r["is_overdue"]) for r in rows] == [(str(late.id), True)]


def test_client_completes_item_and_it_is_audited(portal_client, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    r = portal_client.post(f"{URL}{item.id}/complete/")
    assert r.status_code == 200, r.json()
    assert r.json()["status"] == "done"
    item.refresh_from_db()
    assert item.status == ActionItemStatus.DONE
    assert item.completed_by is not None
    assert item.completed_by.memberships.get().role == Role.CLIENT
    assert item.completed_at is not None
    assert AuditEvent.objects.filter(entity_id=item.id, action="action_item.complete").exists()


def test_completing_twice_is_rejected(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    assert client_a.post(f"{URL}{item.id}/complete/").status_code == 200
    assert client_a.post(f"{URL}{item.id}/complete/").status_code == 400


@pytest.mark.parametrize("role", [Role.ACCOUNTANT, Role.REVIEWER, Role.VIEWER])
def test_only_client_or_owner_completes(org_a, role: str) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    c = client_for(MembershipFactory(org=org_a.org, role=role))
    assert c.post(f"{URL}{item.id}/complete/").status_code == 403


def test_cross_org_item_is_404(portal_client, org_b) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_b.org)
    assert portal_client.post(f"{URL}{item.id}/complete/").status_code == 404
    assert portal_client.get(f"{URL}{item.id}/comments/").status_code == 404
    r = portal_client.post(f"{URL}{item.id}/comments/", {"body": "x"}, format="json")
    assert r.status_code == 404


def test_comment_thread_oldest_first(portal_client, accountant, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    url = f"{URL}{item.id}/comments/"
    assert (
        accountant.post(url, {"body": "Please upload by Friday"}, format="json").status_code == 201
    )
    r = portal_client.post(url, {"body": "Done, uploaded"}, format="json")
    assert r.status_code == 201, r.json()
    rows = portal_client.get(url).json()
    assert [c["body"] for c in rows] == ["Please upload by Friday", "Done, uploaded"]
    assert rows[1]["author_email"]


def test_blank_comment_rejected(portal_client, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    r = portal_client.post(f"{URL}{item.id}/comments/", {"body": "  "}, format="json")
    assert r.status_code == 400


def test_viewer_cannot_comment(viewer_client, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    r = viewer_client.post(f"{URL}{item.id}/comments/", {"body": "hi"}, format="json")
    assert r.status_code == 403


def test_items_are_never_deleted(client_a, org_a) -> None:  # type: ignore[no-untyped-def]
    item = ActionItemFactory(org=org_a.org)
    assert client_a.delete(f"{URL}{item.id}/").status_code == 405
