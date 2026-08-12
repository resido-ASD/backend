from django.urls import path

from apps.financials.api.views import SettlementAPIView, SettlementPreviewAPIView


app_name = "financials"

urlpatterns = [
    path(
        "service-requests/<int:service_request_id>/settlement-preview/",
        SettlementPreviewAPIView.as_view(),
        name="settlement-preview",
    ),
    path(
        "service-requests/<int:service_request_id>/settle/",
        SettlementAPIView.as_view(),
        name="settlement",
    ),
]
