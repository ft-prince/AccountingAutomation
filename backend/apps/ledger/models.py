"""Persistence only. PROJECT_SPECS §15.7: Account, JournalEntry, JournalLine."""

from decimal import Decimal

from django.db import models

from apps.core.models import AppendOnlyMixin, BaseModel, TenantModel
from apps.ledger.domain.chart import GROUPS, CashflowClass, Nature

ZERO = Decimal("0")


def money(**kw):  # type: ignore[no-untyped-def]
    return models.DecimalField(max_digits=14, decimal_places=2, default=ZERO, **kw)


class Account(TenantModel):
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    group = models.CharField(max_length=40, choices=[(g.key, g.label) for g in GROUPS])
    nature = models.CharField(max_length=10, choices=[(n.value, n.value) for n in Nature])
    cashflow_class = models.CharField(
        max_length=10, choices=[(c.value, c.value) for c in CashflowClass]
    )
    party = models.ForeignKey(
        "parties.Party", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    category = models.ForeignKey(
        "parties.ExpenseCategory",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    bank_account = models.ForeignKey(
        "payments.BankAccount",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    is_system = models.BooleanField(default=False)
    # party / category / bank_account are SET_NULL: deleting the source keeps the ledger and its
    # history under the same code and name; only the link is lost (§15.4 G7: never delete postings).

    class Meta(TenantModel.Meta):
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(fields=["org", "code"], name="uq_account_org_code"),
            models.UniqueConstraint(
                fields=["org", "party", "group"],
                condition=models.Q(party__isnull=False),
                name="uq_account_party_group",
            ),
            models.UniqueConstraint(
                fields=["org", "category"],
                condition=models.Q(category__isnull=False),
                name="uq_account_category",
            ),
            models.UniqueConstraint(
                fields=["org", "bank_account"],
                condition=models.Q(bank_account__isnull=False),
                name="uq_account_bank",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class SourceType(models.TextChoices):
    INVOICE = "invoice"
    PAYMENT = "payment"
    OPENING = "opening"


class EntryKind(models.TextChoices):
    POST = "post"
    REVERSAL = "reversal"


class JournalEntry(AppendOnlyMixin, TenantModel):
    """Never edited, never deleted: a change is a reversal plus a new posting (§15.4 G7)."""

    date = models.DateField()
    narration = models.CharField(max_length=300, blank=True)
    source_type = models.CharField(max_length=10, choices=SourceType.choices)
    source_id = models.CharField(max_length=64)  # invoice/payment UUID, or FY label for opening
    kind = models.CharField(max_length=10, choices=EntryKind.choices, default=EntryKind.POST)
    revision = models.PositiveIntegerField(default=1)
    reversal_of = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.RESTRICT, related_name="reversed_by"
    )

    class Meta(TenantModel.Meta):
        ordering = ["-date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["org", "source_type", "source_id", "kind", "revision"],
                name="uq_journal_source_revision",
            )
        ]
        indexes = [
            models.Index(fields=["org", "date"]),
            models.Index(fields=["org", "source_type", "source_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.date} {self.source_type}:{self.source_id} {self.kind} r{self.revision}"


class JournalLine(AppendOnlyMixin, BaseModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.RESTRICT, related_name="lines")
    debit = money()
    credit = money()

    class Meta(BaseModel.Meta):
        ordering = ["created_at"]
        constraints = [
            # §15.4 G8: exactly one side > 0.
            models.CheckConstraint(
                condition=(models.Q(debit__gt=0) & models.Q(credit=0))
                | (models.Q(credit__gt=0) & models.Q(debit=0)),
                name="ck_journal_line_one_side",
            )
        ]
        indexes = [models.Index(fields=["account"])]
