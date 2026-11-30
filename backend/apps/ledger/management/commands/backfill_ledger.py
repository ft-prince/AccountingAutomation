"""§15.8: post every confirmed invoice and every payment; reverse what no longer qualifies.
Idempotent — a second run posts nothing. A source that cannot post is reported, never hidden."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.accounts.models import Organization
from apps.ledger.services.posting import backfill


class Command(BaseCommand):
    help = "Post confirmed invoices and payments to the general ledger (idempotent)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--org", default=None, help="Organization id; default: all")

    def handle(self, *args: Any, **opts: Any) -> None:
        orgs = Organization.objects.all()
        if opts["org"]:
            orgs = orgs.filter(pk=opts["org"])
        for org in orgs:
            counts = backfill(org)
            self.stdout.write(
                f"{org.name}: {counts['invoices']} invoice entries, "
                f"{counts['payments']} payment entries, {len(counts['failed'])} failed"
            )
            for failure in counts["failed"]:
                self.stderr.write(f"  {failure}")
