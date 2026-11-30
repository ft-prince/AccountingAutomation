"""Response shapes for /api/ledger/* and the §15.5 statements. Declared as serializers so the
OpenAPI schema (and the generated frontend types) carry them. Money is a decimal string."""

from rest_framework import serializers

from apps.ledger.models import Account, JournalEntry, JournalLine


def _money(**kw):  # type: ignore[no-untyped-def]
    return serializers.DecimalField(max_digits=14, decimal_places=2, **kw)


# "from" is a Python keyword, so these two are built with type().
DateRangeSerializer = type(
    "DateRangeSerializer",
    (serializers.Serializer,),
    {"from": serializers.DateField(), "to": serializers.DateField()},
)
ColumnSerializer = type(
    "StatementColumnSerializer",
    (serializers.Serializer,),
    {
        "key": serializers.CharField(),
        "label": serializers.CharField(),
        "from": serializers.DateField(),
        "to": serializers.DateField(),
    },
)


class MetaSerializer(serializers.Serializer):
    """§7.1: FY, period, basis, confirmed invoice count, pending count."""

    fy = serializers.CharField()
    period = DateRangeSerializer()
    basis = serializers.CharField()
    invoice_count = serializers.IntegerField()
    pending_count = serializers.IntegerField()


class AccountSerializer(serializers.ModelSerializer):
    balance = _money(read_only=True, help_text="Σ debit − Σ credit, all dates")

    class Meta:
        model = Account
        fields = [
            "id",
            "code",
            "name",
            "group",
            "nature",
            "cashflow_class",
            "party",
            "category",
            "bank_account",
            "is_system",
            "balance",
        ]
        read_only_fields = fields


class JournalLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = JournalLine
        fields = ["id", "account", "account_code", "account_name", "debit", "credit"]
        read_only_fields = fields


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True, read_only=True)
    # plain string: a choice field here would rename the Party KindEnum in the generated types
    kind = serializers.CharField(read_only=True, help_text="post | reversal")

    class Meta:
        model = JournalEntry
        fields = [
            "id",
            "date",
            "narration",
            "source_type",
            "source_id",
            "kind",
            "revision",
            "reversal_of",
            "lines",
            "created_at",
        ]
        read_only_fields = fields


class TrialBalanceRowSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    group = serializers.CharField()
    debit = _money()
    credit = _money()


class DebitCreditSerializer(serializers.Serializer):
    debit = _money()
    credit = _money()


class TrialBalanceSerializer(serializers.Serializer):
    as_of = serializers.DateField()
    rows = TrialBalanceRowSerializer(many=True)
    totals = DebitCreditSerializer()
    meta = MetaSerializer()


class StatementLineSerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]  # stubs: Field.label
    account_id = serializers.UUIDField(allow_null=True)
    code = serializers.CharField(allow_blank=True)
    amounts = serializers.ListField(child=_money())


class StatementSectionSerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]  # stubs: Field.label
    rows = StatementLineSerializer(many=True)
    total = serializers.ListField(child=_money())


class StatementSerializer(serializers.Serializer):
    """P&L, balance sheet and cash flow share this shape: one amount per column."""

    columns = ColumnSerializer(many=True)
    sections = StatementSectionSerializer(many=True)
    totals = StatementLineSerializer(many=True)
    meta = MetaSerializer()


class RatioSerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]  # stubs: Field.label
    value = serializers.CharField(allow_null=True, help_text="Decimal string; null = undefined")
    unit = serializers.ChoiceField(choices=["x", "pct", "inr"])
    formula = serializers.CharField()


class RatiosSerializer(serializers.Serializer):
    as_of = serializers.DateField()
    ratios = RatioSerializer(many=True)
    dso_days = serializers.CharField(allow_null=True)
    dpo_days = serializers.CharField(allow_null=True)
    meta = MetaSerializer()


class StatementAccountSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    group = serializers.CharField()
    nature = serializers.CharField()


class StatementEntryLineSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    entry_id = serializers.UUIDField()
    date = serializers.DateField()
    narration = serializers.CharField(allow_blank=True)
    source_type = serializers.CharField()
    source_id = serializers.CharField()
    kind = serializers.CharField()
    debit = _money()
    credit = _money()
    balance = _money(help_text="Running balance, + debit / − credit")


class AccountStatementSerializer(serializers.Serializer):
    account = StatementAccountSerializer()
    opening_balance = _money()
    lines = StatementEntryLineSerializer(many=True)
    totals = DebitCreditSerializer()
    closing_balance = _money()
    meta = MetaSerializer()


class OpeningBalanceUploadSerializer(serializers.Serializer):
    fy = serializers.RegexField(r"^\d{4}-\d{2}$", help_text='Financial year, e.g. "2026-27"')
    file = serializers.FileField()


class OpeningBalanceResultSerializer(serializers.Serializer):
    entry = JournalEntrySerializer(allow_null=True)
    changed = serializers.BooleanField()
