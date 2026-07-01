from django.urls import path

from apps.service_requests.api.views.assignment import (
    AssignServiceRequestAPIView,
)
from apps.service_requests.api.views.collection import (
    ServiceRequestCollectionAPIView,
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
]