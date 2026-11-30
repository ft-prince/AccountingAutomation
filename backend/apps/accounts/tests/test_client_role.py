"""§16.1: the `client` role is allow-listed — everything not opted in is 403."""

import uuid

import pytest

pytestmark = pytest.mark.django_db

ANY = uuid.uuid4()

FORBIDDEN = [
    ("get", "/api/invoices/"),
    ("get", "/api/invoices/review-queue/"),
    ("post", f"/api/invoices/{ANY}/confirm/"),
    ("post", "/api/invoices/bulk-confirm/"),
    ("get", "/api/mail/threads/"),
    ("get", "/api/mail/review-queue"),
    ("get", "/api/mail/mailboxes/"),
    ("post", f"/api/mail/drafts/{ANY}/approve/"),
    ("post", f"/api/mail/drafts/{ANY}/send/"),
    ("get", "/api/settings"),
    ("put", "/api/settings"),
    ("get", "/api/orgs/current"),
    ("patch", "/api/orgs/current"),
    ("get", "/api/members/"),
    ("post", "/api/members/"),
    ("post", "/api/gstins/"),
    ("get", "/api/api-keys/"),
    ("get", "/api/parties/"),
    ("get", "/api/payments/"),
    ("get", "/api/notifications/"),
    ("get", "/api/forecast/latest"),
    ("post", "/api/forecast/run"),
    ("get", "/api/reports/schedules/"),
    ("post", f"/api/documents/{ANY}/reextract/"),
    ("post", "/api/practice/action-items/"),
    ("post", "/api/practice/clients"),
    ("get", "/api/ledger/accounts/"),
    ("get", "/api/ledger/journal/"),
    ("post", "/api/ledger/opening-balances"),
]


@pytest.mark.parametrize(("method", "url"), FORBIDDEN, ids=[f"{m} {u}" for m, u in FORBIDDEN])
def test_client_is_forbidden(portal_client, method: str, url: str) -> None:  # type: ignore[no-untyped-def]
    r = getattr(portal_client, method)(url, {}, format="json")
    assert r.status_code == 403, (url, r.status_code)


@pytest.mark.parametrize(
    "url",
    [
        "/api/auth/me",
        "/api/reports/summary",
        "/api/reports/tax-liability",
        "/api/documents/",
        "/api/practice/action-items/",
        "/api/practice/clients",
        "/api/reports/pnl-statement",
        "/api/reports/balance-sheet",
        "/api/reports/cash-flow",
        "/api/reports/ratios",
    ],
)
def test_client_may_read(portal_client, url: str) -> None:  # type: ignore[no-untyped-def]
    assert portal_client.get(url).status_code == 200


def test_viewer_still_reads_invoices(viewer_client) -> None:  # type: ignore[no-untyped-def]
    assert viewer_client.get("/api/invoices/").status_code == 200
