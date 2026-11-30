from django.urls import path

from apps.gst.views import ExportView, Gstr1PrecheckView

urlpatterns = [
    path("exports/gstr1/precheck", Gstr1PrecheckView.as_view(), name="gstr1-precheck"),
    path("exports/<slug:kind>", ExportView.as_view(), name="export"),
]
