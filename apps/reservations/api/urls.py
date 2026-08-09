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
from apps.reservations.api.views.sessions import (
    AmenitySessionCollectionAPIView,
    AmenitySessionDetailAPIView,
)
from apps.reservations.api.views.reports import (
    ManagerReservationReportAPIView,
    MarkReservationAttendedAPIView,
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
        "sessions/",
        AmenitySessionCollectionAPIView.as_view(),
        name="session-collection",
    ),
    path(
        "sessions/<int:session_id>/",
        AmenitySessionDetailAPIView.as_view(),
        name="session-detail",
    ),
    path(
        "reports/",
        ManagerReservationReportAPIView.as_view(),
        name="manager-report",
    ),
    path(
        "<int:reservation_id>/attendance/",
        MarkReservationAttendedAPIView.as_view(),
        name="mark-attended",
    ),
    path(
        "<int:reservation_id>/cancel/",
        CancelReservationAPIView.as_view(),
        name="cancel",
    ),
]
