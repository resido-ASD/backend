from django.urls import path

from apps.service_requests.api.views.creation import (
    CreateServiceRequestAPIView,
)


app_name = "service_requests"

urlpatterns = [
    path(
        "",
        CreateServiceRequestAPIView.as_view(),
        name="create",
    ),
]