"""Seeded chart (§15.3) and Ref → Account resolution with get-or-create for automatic ledgers."""

from typing import Any

from apps.accounts.models import Organization
from apps.ledger.domain.chart import GROUP_BY_KEY, SEED_ACCOUNTS, SEED_BY_KEY, category_group
from apps.ledger.domain.posting import PostingError, Ref
from apps.ledger.models import Account
from apps.parties.models import ExpenseCategory, Party
from apps.payments.models import BankAccount
from apps.reporting.services import COGS_CATEGORIES

CODE_HEX = 12  # "DR-" + 12 hex chars of the source UUID; unique enough per org, fits code(20)


def group_fields(group: str) -> dict[str, str]:
    g = GROUP_BY_KEY[group]
    return {"group": g.key, "nature": g.nature.value, "cashflow_class": g.cashflow_class.value}


def ensure_chart(org: Organization) -> None:
    """Idempotent: seeded accounts plus one ledger per existing bank account."""
    existing = set(Account.objects.for_org(org).values_list("code", flat=True))
    Account.objects.bulk_create(
        [
            Account(org=org, code=s.code, name=s.name, is_system=True, **group_fields(s.group))
            for s in SEED_ACCOUNTS
            if s.code not in existing
        ],
        ignore_conflicts=True,
    )
    for bank in BankAccount.objects.for_org(org).exclude(
        pk__in=Account.objects.for_org(org)
        .filter(bank_account__isnull=False)
        .values("bank_account")
    ):
        _bank_account(org, bank)


def _code(prefix: str, pk: Any) -> str:
    return f"{prefix}-{pk.hex[:CODE_HEX].upper()}"


def _party_account(org: Organization, party: Party, group: str) -> Account:
    prefix = "DR" if group == "trade_receivables" else "CR"
    account, _ = Account.objects.get_or_create(
        org=org,
        party=party,
        group=group,
        defaults={
            "code": _code(prefix, party.pk),
            "name": party.display_name or party.legal_name,
            **group_fields(group),
        },
    )
    return account


def _category_account(org: Organization, category: ExpenseCategory) -> Account:
    group = category_group(category.name, frozenset(COGS_CATEGORIES))
    account, _ = Account.objects.get_or_create(
        org=org,
        category=category,
        defaults={
            "code": _code("EX", category.pk),
            "name": category.tally_ledger_name or category.name,
            **group_fields(group),
        },
    )
    return account


def _bank_account(org: Organization, bank: BankAccount) -> Account:
    account, _ = Account.objects.get_or_create(
        org=org,
        bank_account=bank,
        defaults={
            "code": _code("BK", bank.pk),
            "name": bank.name,
            **group_fields("cash_and_equivalents"),
        },
    )
    return account


class Resolver:
    """Ref → Account for one org, cached for the life of one posting."""

    def __init__(self, org: Organization) -> None:
        self.org = org
        self._cache: dict[Ref, Account] = {}

    def account(self, ref: Ref) -> Account:
        if ref not in self._cache:
            self._cache[ref] = self._resolve(ref)
        return self._cache[ref]

    def _resolve(self, ref: Ref) -> Account:
        org = self.org
        if ref.kind == "system":
            code = SEED_BY_KEY[ref.id].code
            found = Account.objects.for_org(org).filter(code=code).first()
            if found is None:
                ensure_chart(org)
                found = Account.objects.for_org(org).get(code=code)
            return found
        if ref.kind == "account":
            return Account.objects.for_org(org).get(pk=ref.id)
        if ref.kind in ("receivable", "payable"):
            party = Party.objects.for_org(org).get(pk=ref.id)
            group = "trade_receivables" if ref.kind == "receivable" else "trade_payables"
            return _party_account(org, party, group)
        if ref.kind == "category":
            return _category_account(org, ExpenseCategory.objects.get(pk=ref.id))
        if ref.kind == "bank":
            return _bank_account(org, BankAccount.objects.for_org(org).get(pk=ref.id))
        raise PostingError(f"Unknown ledger reference {ref!r}")
