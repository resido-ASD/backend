from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager
from apps.reservations.api.serializers.report import (
    AttendanceReservationSerializer,
    ManagerReservationReportSerializer,
)
from apps.reservations.exceptions import (
    AttendanceBeforeSessionEndError,
    InvalidReservationStatusTransitionError,
    ReservationNotFoundError,
)
from apps.reservations.selectors.reports import (
    get_reservation_report_for_manager,
)
from apps.reservations.services.attendance import mark_reservation_attended


class ManagerReservationReportAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="reservations_manager_report",
        summary="Get managed building reservation report",
        description=(
            "Returns reservation statistics only for buildings managed by "
            "the authenticated manager. Reservation details include both "
            "past and future sessions. Utilization is calculated only from "
            "ended sessions as reserved capacity-time divided by available "
            "capacity-time."
        ),
        tags=["Reservation reports"],
        responses={
            status.HTTP_200_OK: ManagerReservationReportSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only building managers can view reports.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        report = get_reservation_report_for_manager(manager=request.user)
        serializer = ManagerReservationReportSerializer(instance=report)

        return Response(serializer.data, status=status.HTTP_200_OK)


class MarkReservationAttendedAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="reservations_mark_attended",
        summary="Mark reservation as attended",
        description=(
            "Marks a confirmed reservation as attended after its session "
            "has ended. The authenticated manager must manage the building."
        ),
        tags=["Reservation reports"],
        request=None,
        responses={
            status.HTTP_200_OK: AttendanceReservationSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "The session has not ended or the reservation is not "
                    "confirmed."
                ),
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only building managers can record attendance.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The reservation does not exist in a building managed "
                    "by the authenticated manager."
                ),
            ),
        },
    )
    def patch(
        self,
        request: Request,
        reservation_id: int,
    ) -> Response:
        try:
            reservation = mark_reservation_attended(
                reservation_id=reservation_id,
                manager=request.user,
            )
        except ReservationNotFoundError:
            return Response(
                {"detail": "Reservation not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except AttendanceBeforeSessionEndError:
            return Response(
                {"detail": "Attendance can be recorded after the session ends."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except InvalidReservationStatusTransitionError:
            return Response(
                {"detail": "Only confirmed reservations can be attended."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = AttendanceReservationSerializer(instance=reservation)
        return Response(serializer.data, status=status.HTTP_200_OK)
