from django.urls import path

from apps.buildings.api.views import (
    ApproveResidencyRequestAPIView,
    ManagerResidencyRequestCollectionAPIView,
    RegistrationBuildingOptionsAPIView,
    RejectResidencyRequestAPIView,
)

app_name = "buildings"

urlpatterns = [
    path(
        "registration-options/",
        RegistrationBuildingOptionsAPIView.as_view(),
        name="registration-options",
    ),
    path(
        "residency-requests/",
        ManagerResidencyRequestCollectionAPIView.as_view(),
        name="manager-residency-request-list",
    ),
    path(
        "residency-requests/<int:residency_request_id>/approve/",
        ApproveResidencyRequestAPIView.as_view(),
        name="approve-residency-request",
    ),
    path(
        "residency-requests/<int:residency_request_id>/reject/",
        RejectResidencyRequestAPIView.as_view(),
        name="reject-residency-request",
    ),
]
