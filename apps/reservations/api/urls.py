from django.urls import path

from apps.reservations.api.views.availability import (
    AmenityAvailabilityAPIView,
)
from apps.reservations.api.views.cancellation import (
    CancelReservationAPIView,
)
from apps.reservations.api.views.collection import (
    ReservationCollectionAPIView,
)


app_name = "reservations"

urlpatterns = [
    path(
        "",
        ReservationCollectionAPIView.as_view(),
        name="collection",
    ),
    path(
        "availability/",
        AmenityAvailabilityAPIView.as_view(),
        name="availability",
    ),
    path(
        "<int:reservation_id>/cancel/",
        CancelReservationAPIView.as_view(),
        name="cancel",
    ),
]
