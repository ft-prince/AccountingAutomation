from typing import Any

from apps.core.api import OrgScopedViewSet, current_org
from apps.costing.models import CostCentre
from apps.costing.serializers import CostCentreSerializer


class CostCentreViewSet(OrgScopedViewSet):
    """§17. Owner/accountant manage (OrgScopedViewSet write roles); everyone in the org reads.
    No DELETE: archive with is_active=false so tagged invoices keep their centre."""

    queryset = CostCentre.objects.all()
    serializer_class = CostCentreSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer: Any) -> None:
        serializer.save(org=current_org(self.request))
