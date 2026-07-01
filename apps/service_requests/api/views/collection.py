from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import (
    IsResident,
    IsResidentOrManager,
)
from apps.service_requests.api.serializers.creation import (
    CreateServiceRequestSerializer,
)
from apps.service_requests.api.serializers.listing import (
    ServiceRequestListSerializer,
)
from apps.service_requests.api.serializers.service_request import (
    ServiceRequestDetailSerializer,
)
from apps.service_requests.exceptions import (
    BuildingNotFoundError,
    InvalidUnitError,
)
from apps.service_requests.selectors.listing import (
    list_service_requests_for_user,
)
from apps.service_requests.services.creation import (
    create_service_request,
)


class ServiceRequestCollectionAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            permission_classes = (IsResident,)
        else:
            permission_classes = (IsResidentOrManager,)

        return [
            permission()
            for permission in permission_classes
        ]

    @extend_schema(
        operation_id="service_request_list",
        summary="List service requests",
        description=(
            "Returns the authenticated resident's own requests or "
            "the requests belonging to buildings managed by the "
            "authenticated manager."
        ),
        tags=["Service Requests"],
        responses={
            status.HTTP_200_OK: ServiceRequestListSerializer(
                many=True,
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided "
                    "or are invalid."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "Only residents and managers can access "
                    "this endpoint."
                ),
            ),
        },
    )
    def get(self, request: Request) -> Response:
        service_requests = list_service_requests_for_user(
            user=request.user,
        )

        output_serializer = ServiceRequestListSerializer(
            instance=service_requests,
            many=True,
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        operation_id="service_request_create",
        summary="Create service request",
        description=(
            "Creates a new service request for the authenticated "
            "resident. The resident and initial status are assigned "
            "automatically."
        ),
        tags=["Service Requests"],
        request=CreateServiceRequestSerializer,
        responses={
            status.HTTP_201_CREATED: ServiceRequestDetailSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "Request data, building, or unit is invalid."
                ),
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided "
                    "or are invalid."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "Only residents can create service requests."
                ),
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = CreateServiceRequestSerializer(
            data=request.data,
        )
        input_serializer.is_valid(raise_exception=True)

        try:
            service_request = create_service_request(
                resident=request.user,
                **input_serializer.validated_data,
            )
        except BuildingNotFoundError:
            return Response(
                data={
                    "building_id": [
                        "The selected building does not exist.",
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except InvalidUnitError:
            return Response(
                data={
                    "unit_id": [
                        (
                            "The selected unit does not exist or "
                            "does not belong to the selected building."
                        ),
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        output_serializer = ServiceRequestDetailSerializer(
            instance=service_request,
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_201_CREATED,
        )