"""§15.3: every new organisation gets its seeded chart of accounts."""

from typing import Any

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import Organization


@receiver(post_save, sender=Organization)
def _seed_chart_for_new_org(sender: Any, instance: Organization, created: bool, **kw: Any) -> None:
    if created:
        from apps.ledger.services.chart import ensure_chart

        ensure_chart(instance)
