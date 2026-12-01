from rest_framework.routers import DefaultRouter

from apps.costing.views import CostCentreViewSet

router = DefaultRouter()
router.register("cost-centres", CostCentreViewSet, basename="cost-centre")
urlpatterns = router.urls
