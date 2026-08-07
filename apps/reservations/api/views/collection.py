from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsResident
from apps.reservations.api.serializers.creation import (
    CreateReservationSerializer,
)
from apps.reservations.api.serializers.reservation import (
    ReservationSerializer,
)
from apps.reservations.exceptions import (
    AmenityNotFoundError,
    AmenityUnavailableError,
    ConflictingReservationError,
    InvalidReservationTimeError,
    ReservationAccessDeniedError,
    ReservationCapacityExceededError,
)
from apps.reservations.selectors.listing import (
    list_reservations_for_user,
)
from apps.reservations.services.creation import create_reservation


class ReservationCollectionAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="reservations_list",
        summary="List own reservations",
        description=(
            "Returns the authenticated resident's reservation history. "
            "Residents cannot view reservations belonging to other users."
        ),
        tags=["Reservations"],
        responses={
            status.HTTP_200_OK: ReservationSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided or "
                    "are invalid."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can list reservations.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        reservations = list_reservations_for_user(user=request.user)
        output_serializer = ReservationSerializer(
            instance=reservations,
            many=True,
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        operation_id="reservations_create",
        summary="Create reservation",
        description=(
            "Creates a confirmed amenity reservation. Capacity is checked "
            "inside a database transaction while the amenity row is locked, "
            "preventing concurrent requests from overbooking the session."
        ),
        tags=["Reservations"],
        request=CreateReservationSerializer,
        responses={
            status.HTTP_201_CREATED: ReservationSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "The time range is invalid or the amenity is inactive."
                ),
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided or "
                    "are invalid."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "The resident does not belong to the amenity building."
                ),
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The selected amenity does not exist.",
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description=(
                    "The session is full or the resident already has an "
                    "overlapping reservation for this amenity."
                ),
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = CreateReservationSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            reservation = create_reservation(
                user=request.user,
                **input_serializer.validated_data,
            )
        except AmenityNotFoundError:
            return Response(
                data={"detail": "Amenity not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except AmenityUnavailableError:
            return Response(
                data={"detail": "Amenity is not active."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except InvalidReservationTimeError:
            return Response(
                data={"detail": "Reservation time range is invalid."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ReservationAccessDeniedError:
            return Response(
                data={
                    "detail": (
                        "You cannot reserve amenities in this building."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        except ReservationCapacityExceededError:
            return Response(
                data={"detail": "No capacity remains for this session."},
                status=status.HTTP_409_CONFLICT,
            )
        except ConflictingReservationError:
            return Response(
                data={
                    "detail": (
                        "You already have an overlapping reservation "
                        "for this amenity."
                    ),
                },
                status=status.HTTP_409_CONFLICT,
            )

        output_serializer = ReservationSerializer(instance=reservation)

        return Response(
            data=output_serializer.data,
            status=status.HTTP_201_CREATED,
        )

