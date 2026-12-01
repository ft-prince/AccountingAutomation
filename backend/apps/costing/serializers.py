from rest_framework import serializers

from apps.costing.models import CostCentre


class CostCentreSerializer(serializers.ModelSerializer):
    class Meta:
        model = CostCentre
        fields = ["id", "name", "code", "kind", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value: str) -> str:
        org = self.context["request"].org
        clash = CostCentre.objects.for_org(org).filter(name__iexact=value.strip())
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("A cost centre with this name already exists.")
        return value.strip()
