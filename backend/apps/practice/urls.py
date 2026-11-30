from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.practice import views

router = DefaultRouter()
router.register("practice/action-items", views.ActionItemViewSet, basename="action-item")

urlpatterns = [
    path("practice/clients", views.PracticeClientsView.as_view(), name="practice-clients"),
    *router.urls,
]
