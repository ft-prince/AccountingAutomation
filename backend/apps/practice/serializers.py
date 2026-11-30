from datetime import date

from rest_framework import serializers

from apps.accounts.serializers import GSTINProfileSerializer
from apps.practice.models import ActionItem, ActionItemComment, ActionItemStatus


class ActionItemSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, allow_null=True, default=None
    )
    completed_by_email = serializers.EmailField(
        source="completed_by.email", read_only=True, allow_null=True, default=None
    )
    is_overdue = serializers.SerializerMethodField()

    class Meta:
        model = ActionItem
        fields = [
            "id",
            "title",
            "body",
            "kind",
            "status",
            "due_date",
            "is_overdue",
            "created_by_email",
            "completed_by_email",
            "completed_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "completed_at", "created_at"]

    def get_is_overdue(self, obj: ActionItem) -> bool:
        return bool(
            obj.status == ActionItemStatus.OPEN and obj.due_date and obj.due_date < date.today()
        )


class ActionItemCommentSerializer(serializers.ModelSerializer):
    author_email = serializers.EmailField(
        source="author.email", read_only=True, allow_null=True, default=None
    )

    class Meta:
        model = ActionItemComment
        fields = ["id", "body", "author_email", "created_at"]
        read_only_fields = ["id", "created_at"]


class ClientOrgCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    legal_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    pan = serializers.RegexField(r"^[A-Za-z]{5}[0-9]{4}[A-Za-z]$", required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    client_email = serializers.EmailField(required=False, allow_blank=True)

    def validate_pan(self, value: str) -> str:
        return value.upper()

    def validate_gstin(self, value: str) -> dict[str, str] | None:
        """§3.1 via the GSTIN profile serializer: checksum, state code, uniqueness."""
        if not value:
            return None
        gstin = value.upper()
        # state_code is required by the model serializer; its validate() re-derives it.
        data = {"gstin": gstin, "state_code": gstin[:2], "is_default": True}
        ser = GSTINProfileSerializer(data=data)
        if not ser.is_valid():
            raise serializers.ValidationError(ser.errors.get("gstin", ser.errors))
        return dict(ser.validated_data)


class ClientRowSerializer(serializers.Serializer):
    """§16.3 practice dashboard row; built by services.client_rows."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    role = serializers.CharField()
    gstins = serializers.ListField(child=serializers.CharField())
    invoices_awaiting_review = serializers.IntegerField()
    receivables = serializers.DecimalField(max_digits=14, decimal_places=2)
    payables = serializers.DecimalField(max_digits=14, decimal_places=2)
    next_gst_due = serializers.DictField(child=serializers.CharField(), allow_null=True)
    open_action_items = serializers.IntegerField()
    overdue_action_items = serializers.IntegerField()
