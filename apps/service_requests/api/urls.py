from django.urls import path

from apps.service_requests.api.views.assignment import (
    AssignServiceRequestAPIView,
)
from apps.service_requests.api.views.collection import (
    ServiceRequestCollectionAPIView,
)
from apps.service_requests.api.views.status_update import (
    UpdateServiceRequestStatusAPIView,
)


app_name = "service_requests"

urlpatterns = [
    path(
        "",
        ServiceRequestCollectionAPIView.as_view(),
        name="collection",
    ),
    path(
        "<int:service_request_id>/assign/",
        AssignServiceRequestAPIView.as_view(),
        name="assign",
    ),
    path(
        "<int:service_request_id>/status/",
        UpdateServiceRequestStatusAPIView.as_view(),
        name="status-update",
    ),
]