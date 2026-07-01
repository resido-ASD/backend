from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiResponse, extend_schema

from apps.accounts.permissions import IsManager
from apps.service_requests.api.serializers.assignment import (
    AssignServiceRequestSerializer,
)
from apps.service_requests.api.serializers.service_request import (
    ServiceRequestDetailSerializer,
)
from apps.service_requests.exceptions import (
    InvalidServiceWorkerError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
)
from apps.service_requests.services.assignment import (
    assign_service_request,
)


class AssignServiceRequestAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="service_request_assign",
        summary="Assign service request",
        description=(
            "Assigns a service request to an active service worker. "
            "Only the manager of the related building can perform "
            "this operation."
        ),
        tags=["Service Requests"],
        request=AssignServiceRequestSerializer,
        responses={
            status.HTTP_200_OK: ServiceRequestDetailSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "Request data is invalid or the selected user is "
                    "not an active service worker."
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
                    "The authenticated user is not a manager or cannot "
                    "manage this service request."
                ),
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The service request does not exist.",
            ),
        },
    )
    def patch(
        self,
        request: Request,
        service_request_id: int,
    ) -> Response:
        input_serializer = AssignServiceRequestSerializer(
            data=request.data,
        )
        input_serializer.is_valid(raise_exception=True)

        try:
            service_request = assign_service_request(
                service_request_id=service_request_id,
                manager=request.user,
                worker_id=input_serializer.validated_data["worker_id"],
            )
        except ServiceRequestNotFoundError:
            return Response(
                data={
                    "detail": "Service request not found.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        except ServiceRequestAccessDeniedError:
            return Response(
                data={
                    "detail": (
                        "You cannot manage this service request."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        except InvalidServiceWorkerError:
            return Response(
                data={
                    "worker_id": [
                        (
                            "The selected user is not an active "
                            "service worker."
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
            status=status.HTTP_200_OK,
        )