from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsResident
from apps.reservations.api.serializers.reservation import (
    ReservationSerializer,
)
from apps.reservations.exceptions import (
    InvalidReservationStatusTransitionError,
    ReservationNotFoundError,
)
from apps.reservations.services.cancellation import cancel_reservation


class CancelReservationAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="reservations_cancel",
        summary="Cancel reservation",
        description=(
            "Changes the authenticated resident's reservation status to "
            "cancelled. Repeating the request is safe and returns the "
            "already-cancelled reservation. Reservations belonging to "
            "other users are reported as not found."
        ),
        tags=["Reservations"],
        request=None,
        responses={
            status.HTTP_200_OK: ReservationSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided or "
                    "are invalid."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can cancel reservations.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The reservation does not exist or belongs to another "
                    "resident."
                ),
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="An attended reservation cannot be cancelled.",
            ),
        },
    )
    def patch(
        self,
        request: Request,
        reservation_id: int,
    ) -> Response:
        try:
            reservation = cancel_reservation(
                reservation_id=reservation_id,
                user=request.user,
            )
        except ReservationNotFoundError:
            return Response(
                data={"detail": "Reservation not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidReservationStatusTransitionError:
            return Response(
                data={"detail": "An attended reservation cannot be cancelled."},
                status=status.HTTP_409_CONFLICT,
            )

        output_serializer = ReservationSerializer(instance=reservation)

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )
