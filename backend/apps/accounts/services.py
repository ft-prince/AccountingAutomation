"""Orchestration, transactions, side effects."""

from apps.accounts.models import Organization, OrgMembership, User


def invite_member(org: Organization, email: str, role: str) -> tuple[OrgMembership, bool]:
    """Add `email` to `org` with `role`; (membership, created). An existing membership is
    returned untouched. ponytail: no invitation email — the user sets a password out of band."""
    user, _ = User.objects.get_or_create(email=email)
    return OrgMembership.objects.get_or_create(org=org, user=user, defaults={"role": role})
