"""PROJECT_SPECS §16: action items and the CA's cross-client practice dashboard."""

from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import GSTINProfile, Organization, OrgMembership, Role, User
from apps.accounts.services import invite_member
from apps.core.audit import record
from apps.invoices.models import Invoice, InvoiceStatus
from apps.practice.models import ActionItem, ActionItemStatus
from apps.reporting.services import MONEY, OUTSTANDING, ZERO, next_return_due, open_invoices

PRACTICE_ROLES = (Role.OWNER, Role.ACCOUNTANT)


def complete_action_item(item: ActionItem, user: User) -> ActionItem:
    if item.status == ActionItemStatus.DONE:
        raise ValidationError("Action item is already done.")
    item.status = ActionItemStatus.DONE
    item.completed_by = user
    item.completed_at = timezone.now()
    item.save(update_fields=["status", "completed_by", "completed_at", "updated_at"])
    record(
        item.org,
        actor=user,
        entity=item,
        action="action_item.complete",
        before={"status": ActionItemStatus.OPEN},
        after={"status": ActionItemStatus.DONE},
    )
    return item


def can_run_practice(user: User) -> bool:
    return OrgMembership.objects.filter(user=user, role__in=PRACTICE_ROLES).exists()


def client_rows(user: User, today: date) -> list[dict[str, Any]]:
    """One row per org where `user` is owner or accountant. Every metric is one grouped query
    across all those orgs — the count of queries does not grow with the number of clients."""
    memberships = list(
        OrgMembership.objects.filter(user=user, role__in=PRACTICE_ROLES)
        .select_related("org")
        .order_by("org__name")
    )
    org_ids = [m.org_id for m in memberships]

    gstins: dict[Any, list[str]] = {}
    for org_id, gstin in (
        GSTINProfile.objects.filter(org_id__in=org_ids)
        .order_by("gstin")
        .values_list("org_id", "gstin")
    ):
        gstins.setdefault(org_id, []).append(gstin)

    invoices = Invoice.objects.filter(org_id__in=org_ids)
    review = dict(
        invoices.filter(status=InvoiceStatus.NEEDS_REVIEW)
        .values("org_id")
        .annotate(n=Count("id"))
        .values_list("org_id", "n")
    )
    balances = {
        r["org_id"]: r
        for r in open_invoices(invoices)
        .values("org_id")
        .annotate(
            receivables=Coalesce(
                Sum(OUTSTANDING, filter=Q(direction="outward")), ZERO, output_field=MONEY
            ),
            payables=Coalesce(
                Sum(OUTSTANDING, filter=Q(direction="inward")), ZERO, output_field=MONEY
            ),
        )
    }
    actions = {
        r["org_id"]: r
        for r in ActionItem.objects.filter(org_id__in=org_ids, status=ActionItemStatus.OPEN)
        .values("org_id")
        .annotate(open=Count("id"), overdue=Count("id", filter=Q(due_date__lt=today)))
    }

    next_due = next_return_due(today)
    rows = []
    for m in memberships:
        org: Organization = m.org
        balance = balances.get(org.id, {})
        action = actions.get(org.id, {})
        rows.append(
            {
                "id": org.id,
                "name": org.name,
                "role": m.role,
                "gstins": gstins.get(org.id, []),
                "invoices_awaiting_review": review.get(org.id, 0),
                "receivables": balance.get("receivables", ZERO),
                "payables": balance.get("payables", ZERO),
                # Same §3.8 calendar for every monthly filer; no GSTIN means no GST return.
                "next_gst_due": next_due if gstins.get(org.id) else None,
                "open_action_items": action.get("open", 0),
                "overdue_action_items": action.get("overdue", 0),
            }
        )
    return rows


@transaction.atomic
def create_client_org(
    user: User,
    *,
    name: str,
    legal_name: str = "",
    pan: str = "",
    gstin: dict[str, Any] | None = None,
    client_email: str = "",
) -> Organization:
    """§16.3: new client org with the caller as owner (the CA runs the books), optional first
    GSTIN (already validated) as default, optional `client` member via the same path as
    POST /api/members."""
    org = Organization.objects.create(name=name, legal_name=legal_name, pan=pan)
    OrgMembership.objects.create(org=org, user=user, role=Role.OWNER)
    if gstin:
        GSTINProfile.objects.create(org=org, **gstin)
    if client_email:
        invite_member(org, client_email, Role.CLIENT)
    record(org, actor=user, entity=org, action="org.create_client")
    return org
