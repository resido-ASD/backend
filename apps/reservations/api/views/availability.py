from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsResident
from apps.reservations.api.serializers.availability import (
    AmenityAvailabilitySerializer,
)
from apps.reservations.selectors.availability import (
    list_amenity_availability,
)


class AmenityAvailabilityAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="reservations_available_sessions_list",
        summary="List available predefined sessions",
        description=(
            "Returns active amenities in the authenticated resident's "
            "buildings with their predefined future sessions. Remaining "
            "capacity is calculated from confirmed reservations; "
            "cancelled reservations do not consume capacity."
        ),
        tags=["Reservations"],
        responses={
            status.HTTP_200_OK: AmenityAvailabilitySerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided or "
                    "are invalid."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can view amenity availability.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        amenities = list_amenity_availability(
            user=request.user,
        )

        output_serializer = AmenityAvailabilitySerializer(
            instance=amenities,
            many=True,
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )
