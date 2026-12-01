from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.invoices.letterhead import letterhead_for
from apps.invoices.models import Invoice, InvoiceLine, ValidationIssue


class LineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = [
            "id",
            "line_no",
            "description",
            "hsn_sac",
            "quantity",
            "uom",
            "unit_price",
            "discount",
            "taxable_value",
            "rate",
            "cess_rate",
            "cgst",
            "sgst",
            "igst",
            "cess",
            "line_total",
            "category",
            "confidence",
        ]


class IssueSerializer(serializers.ModelSerializer):
    class Meta:
        model = ValidationIssue
        fields = [
            "id",
            "code",
            "severity",
            "field",
            "message",
            "resolved_by",
            "resolved_at",
            "note",
        ]


class InvoiceListSerializer(serializers.ModelSerializer):
    cost_centre_name = serializers.CharField(
        source="cost_centre.name", read_only=True, allow_null=True, default=None
    )
    party_name = serializers.CharField(source="party.legal_name", read_only=True)
    confidence_field = serializers.SerializerMethodField()

    def get_confidence_field(self, obj: Invoice) -> str | None:
        """The core field that set the headline confidence; None for manual entries."""
        run = obj.extraction_run
        if run is None or not run.field_confidence:
            return None
        from apps.invoices.services import core_confidence

        return core_confidence(run.field_confidence)[1] or None

    outstanding = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    issue_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "cost_centre",
            "cost_centre_name",
            "id",
            "invoice_number",
            "invoice_date",
            "due_date",
            "direction",
            "party",
            "party_name",
            "supply_type",
            "taxable_value",
            "cgst",
            "sgst",
            "igst",
            "cess",
            "total",
            "amount_paid",
            "outstanding",
            "payment_status",
            "status",
            "validation_status",
            "confidence",
            "fy",
            "period_month",
            "issue_count",
            "confidence_field",
            "created_at",
        ]


class PartyBlockSerializer(serializers.Serializer):
    name = serializers.CharField()
    address = serializers.CharField(allow_blank=True)
    gstin = serializers.CharField(allow_blank=True)
    state = serializers.CharField(allow_blank=True)
    phone = serializers.CharField(allow_blank=True)
    email = serializers.CharField(allow_blank=True)
    website = serializers.CharField(allow_blank=True)
    udyam_no = serializers.CharField(allow_blank=True)


class LetterheadSerializer(serializers.Serializer):
    seller = PartyBlockSerializer()
    bill_to = PartyBlockSerializer()
    ship_to = PartyBlockSerializer()
    place_of_supply = serializers.CharField(allow_blank=True)
    terms = serializers.CharField(allow_blank=True)


class InvoiceDetailSerializer(InvoiceListSerializer):
    lines = LineSerializer(many=True, read_only=True)
    letterhead = serializers.SerializerMethodField()
    issues = IssueSerializer(many=True, read_only=True)
    document = serializers.UUIDField(source="document_id", read_only=True)

    class Meta(InvoiceListSerializer.Meta):
        fields = InvoiceListSerializer.Meta.fields + [
            "lines",
            "issues",
            "document",
            "extraction_run",
            "gstin_profile",
            "place_of_supply_state_code",
            "is_reverse_charge",
            "irn",
            "has_qr",
            "currency",
            "round_off",
            "itc_eligible",
            "itc_blocked_reason",
            "duplicate_of",
            "reviewed_by",
            "reviewed_at",
            "notes",
            "bank_details",
            "payment_terms",
            "layout_hash",
            "updated_at",
            "letterhead",
        ]

    @extend_schema_field(LetterheadSerializer)
    def get_letterhead(self, obj: Invoice) -> dict[str, Any]:
        return letterhead_for(obj)


class LineWriteSerializer(serializers.Serializer):
    description = serializers.CharField(allow_blank=True, required=False, default="")
    hsn_sac = serializers.CharField(allow_blank=True, required=False, default="")
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1"))
    uom = serializers.CharField(allow_blank=True, required=False, default="")
    unit_price = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    discount = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    rate = serializers.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"))
    cess_rate = serializers.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"))


class InvoicePatchSerializer(serializers.ModelSerializer):
    lines = LineWriteSerializer(many=True, required=False)

    class Meta:
        model = Invoice
        fields = [
            "invoice_number",
            "invoice_date",
            "due_date",
            "place_of_supply_state_code",
            "supply_type",
            "is_reverse_charge",
            "irn",
            "has_qr",
            "party",
            "itc_eligible",
            "itc_blocked_reason",
            "notes",
            "payment_terms",
            "cost_centre",
            "lines",
        ]
        extra_kwargs = {f: {"required": False} for f in fields}

    def _same_org(self, value, label: str):  # type: ignore[no-untyped-def]
        # PrimaryKeyRelatedField looks across all tenants; refuse anything not in this org.
        if value is not None and self.instance is not None and value.org_id != self.instance.org_id:
            raise serializers.ValidationError(f"Unknown {label}.")
        return value

    def validate_cost_centre(self, value):  # type: ignore[no-untyped-def]
        return self._same_org(value, "cost centre")

    def validate_party(self, value):  # type: ignore[no-untyped-def]
        return self._same_org(value, "party")

    def validate(self, attrs):  # type: ignore[no-untyped-def]
        if "amount_paid" in self.initial_data or "payment_status" in self.initial_data:
            raise serializers.ValidationError(
                "amount_paid and payment_status are derived from allocations."
            )
        if attrs.get("itc_eligible") is False and not attrs.get("itc_blocked_reason"):
            raise serializers.ValidationError(
                {"itc_blocked_reason": "Required when blocking ITC (§3.7)."}
            )
        return attrs


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")
    force = serializers.BooleanField(required=False, default=False)


class DuplicateSerializer(serializers.Serializer):
    duplicate_of = serializers.UUIDField(required=False)


class BulkSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)
    force = serializers.BooleanField(required=False, default=False)


class ManualLineSerializer(serializers.Serializer):
    description = serializers.CharField(allow_blank=True, required=False, default="")
    hsn_sac = serializers.CharField(allow_blank=True, required=False, default="")
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3, default=Decimal("1"))
    uom = serializers.CharField(allow_blank=True, required=False, default="")
    unit_price = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    discount = serializers.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0"))
    rate = serializers.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"))
    cess_rate = serializers.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0"))


class InvoiceCreateSerializer(serializers.Serializer):
    """Manual entry. Totals are never accepted from the client; they are recomputed server-side."""

    party = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=["inward", "outward"])
    invoice_number = serializers.CharField(max_length=32)
    invoice_date = serializers.DateField()
    due_date = serializers.DateField(required=False, allow_null=True)
    gstin_profile = serializers.UUIDField(required=False, allow_null=True)
    place_of_supply_state_code = serializers.CharField(
        max_length=2, required=False, allow_blank=True
    )
    is_reverse_charge = serializers.BooleanField(required=False, default=False)
    irn = serializers.CharField(max_length=64, required=False, allow_blank=True)
    currency = serializers.CharField(max_length=3, required=False, default="INR")
    notes = serializers.CharField(required=False, allow_blank=True)
    payment_terms = serializers.CharField(max_length=100, required=False, allow_blank=True)
    lines = ManualLineSerializer(many=True, allow_empty=False)
