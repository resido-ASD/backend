from django.urls import path

from apps.reservations.api.views.availability import (
    AmenityAvailabilityAPIView,
)


app_name = "reservations"

urlpatterns = [
    path(
        "availability/",
        AmenityAvailabilityAPIView.as_view(),
        name="availability",
    ),
]

