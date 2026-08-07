from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsResident
from apps.reservations.api.serializers.availability import (
    AmenityAvailabilityQuerySerializer,
    AmenityAvailabilitySerializer,
)
from apps.reservations.selectors.availability import (
    list_amenity_availability,
)


class AmenityAvailabilityAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="reservations_amenity_availability_list",
        summary="List available amenity sessions",
        description=(
            "Returns active amenities in the authenticated resident's "
            "buildings for the requested time range. Remaining capacity "
            "is calculated from overlapping confirmed reservations; "
            "cancelled reservations do not consume capacity."
        ),
        tags=["Reservations"],
        parameters=[AmenityAvailabilityQuerySerializer],
        responses={
            status.HTTP_200_OK: AmenityAvailabilitySerializer(many=True),
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "The time range is missing, invalid, or ends before "
                    "it starts."
                ),
            ),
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
        input_serializer = AmenityAvailabilityQuerySerializer(
            data=request.query_params,
        )
        input_serializer.is_valid(raise_exception=True)

        start_time = input_serializer.validated_data["start_time"]
        end_time = input_serializer.validated_data["end_time"]
        amenities = list_amenity_availability(
            user=request.user,
            start_time=start_time,
            end_time=end_time,
        )

        output_serializer = AmenityAvailabilitySerializer(
            instance=amenities,
            many=True,
            context={
                "start_time": start_time,
                "end_time": end_time,
            },
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )
