from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager
from apps.reservations.api.serializers.session import (
    AmenitySessionSerializer,
    CreateAmenitySessionSerializer,
    UpdateAmenitySessionSerializer,
)
from apps.reservations.exceptions import (
    AmenityNotFoundError,
    AmenitySessionConflictError,
    AmenitySessionHasReservationsError,
    AmenitySessionNotFoundError,
    AmenityUnavailableError,
    InvalidReservationTimeError,
    ReservationAccessDeniedError,
)
from apps.reservations.selectors.sessions import list_sessions_for_manager
from apps.reservations.services.sessions import (
    create_amenity_session,
    update_amenity_session,
)


class AmenitySessionCollectionAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="reservations_sessions_list",
        summary="List managed amenity sessions",
        description=(
            "Returns predefined sessions belonging to buildings managed "
            "by the authenticated manager."
        ),
        tags=["Reservations"],
        responses={
            status.HTTP_200_OK: AmenitySessionSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers can manage amenity sessions.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        sessions = list_sessions_for_manager(manager=request.user)
        serializer = AmenitySessionSerializer(sessions, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        operation_id="reservations_sessions_create",
        summary="Create amenity session",
        description=(
            "Creates a future predefined session for an amenity managed "
            "by the authenticated manager."
        ),
        tags=["Reservations"],
        request=CreateAmenitySessionSerializer,
        responses={
            status.HTTP_201_CREATED: AmenitySessionSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="The amenity or time range is unavailable.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The manager does not manage this amenity.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The selected amenity does not exist.",
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="The amenity already has an overlapping session.",
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = CreateAmenitySessionSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            session = create_amenity_session(
                manager=request.user,
                **input_serializer.validated_data,
            )
        except AmenityNotFoundError:
            return Response(
                {"detail": "Amenity not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except ReservationAccessDeniedError:
            return Response(
                {"detail": "You cannot manage this amenity."},
                status=status.HTTP_403_FORBIDDEN,
            )
        except (AmenityUnavailableError, InvalidReservationTimeError):
            return Response(
                {"detail": "Amenity or session time is unavailable."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AmenitySessionConflictError:
            return Response(
                {"detail": "An overlapping active session already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        output_serializer = AmenitySessionSerializer(session)
        return Response(
            output_serializer.data,
            status=status.HTTP_201_CREATED,
        )


class AmenitySessionDetailAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="reservations_sessions_update",
        summary="Update amenity session",
        description=(
            "Updates a managed session. Session times cannot change while "
            "confirmed reservations exist, but the session can be disabled."
        ),
        tags=["Reservations"],
        request=UpdateAmenitySessionSerializer,
        responses={
            status.HTTP_200_OK: AmenitySessionSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "The time range is invalid or reserved session times "
                    "were changed."
                ),
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The manager does not manage this session.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The selected session does not exist.",
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="The updated session overlaps another session.",
            ),
        },
    )
    def patch(
        self,
        request: Request,
        session_id: int,
    ) -> Response:
        input_serializer = UpdateAmenitySessionSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            session = update_amenity_session(
                manager=request.user,
                session_id=session_id,
                **input_serializer.validated_data,
            )
        except AmenitySessionNotFoundError:
            return Response(
                {"detail": "Amenity session not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except ReservationAccessDeniedError:
            return Response(
                {"detail": "You cannot manage this amenity session."},
                status=status.HTTP_403_FORBIDDEN,
            )
        except (
            AmenitySessionHasReservationsError,
            InvalidReservationTimeError,
        ):
            return Response(
                {"detail": "Reserved session times cannot be changed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AmenitySessionConflictError:
            return Response(
                {"detail": "An overlapping active session already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        output_serializer = AmenitySessionSerializer(session)
        return Response(output_serializer.data, status=status.HTTP_200_OK)

