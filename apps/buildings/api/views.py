from django.db.models import Prefetch
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.buildings.api.serializers import (
    RegistrationBuildingOptionSerializer,
)
from apps.buildings.models import Building, Unit


class RegistrationBuildingOptionsAPIView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(
        operation_id="buildings_registration_options",
        summary="List selectable buildings and units",
        description=(
            "Returns active buildings and selectable units for resident "
            "registration without exposing managers or resident data."
        ),
        tags=["Buildings"],
        auth=[],
        responses={
            status.HTTP_200_OK: RegistrationBuildingOptionSerializer(
                many=True,
            ),
        },
    )
    def get(self, request: Request) -> Response:
        selectable_units = Unit.objects.exclude(
            occupancy_status=Unit.OccupancyStatus.MAINTENANCE,
        ).order_by("floor_number", "unit_number")
        buildings = (
            Building.objects.filter(status=Building.Status.ACTIVE)
            .prefetch_related(
                Prefetch(
                    "units",
                    queryset=selectable_units,
                    to_attr="registration_units",
                ),
            )
            .order_by("name")
        )
        serializer = RegistrationBuildingOptionSerializer(
            buildings,
            many=True,
        )
        return Response(serializer.data, status=status.HTTP_200_OK)
