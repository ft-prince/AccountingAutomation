from decimal import Decimal

import pytest
from django.core.management import call_command

from apps.accounts.models import Organization
from apps.invoices.factories import InvoiceFactory
from apps.mail.management.commands.seed_demo_mail import DEMO_MAILBOX, SCENARIOS
from apps.mail.models import EmailDraft, EmailMessage, EmailThread, MailboxConnection

pytestmark = pytest.mark.django_db


def test_seed_demo_mail_is_additive_idempotent_and_flags_injection() -> None:
    org = Organization.objects.create(name="Nexren Demo")
    totals = {"NX/26-27/0143": Decimal("370048.00")}  # the amount the clean draft quotes
    for s in SCENARIOS:
        InvoiceFactory(
            org=org,
            invoice_number=s.invoice_number,
            **({"total": totals[s.invoice_number]} if s.invoice_number in totals else {}),
        )

    call_command("seed_demo_mail")
    call_command("seed_demo_mail")

    assert EmailThread.objects.filter(org=org).count() == len(SCENARIOS)
    mailbox = MailboxConnection.objects.get(org=org, email_address=DEMO_MAILBOX)
    assert mailbox.status == "revoked" and mailbox.encrypted_tokens == ""  # never syncs/sends
    bad = EmailMessage.objects.get(thread__provider_thread_id="demo-vedanta-injection")
    assert bad.injection_flag
    draft = EmailDraft.objects.get(thread__provider_thread_id="demo-vedanta-injection")
    assert "injection_suspected" in draft.guardrail_flags and draft.status == "pending_review"
    clean = EmailDraft.objects.get(thread__provider_thread_id="demo-adani-payment")
    assert clean.guardrail_flags == []
