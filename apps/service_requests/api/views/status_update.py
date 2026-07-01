from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrServiceWorker
from apps.service_requests.api.serializers.service_request import (
    ServiceRequestDetailSerializer,
)
from apps.service_requests.api.serializers.status_update import (
    UpdateServiceRequestStatusSerializer,
)
from apps.service_requests.exceptions import (
    InvalidStatusTransitionError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
)
from apps.service_requests.services.status_update import (
    update_service_request_status,
)


class UpdateServiceRequestStatusAPIView(APIView):
    permission_classes = (IsManagerOrServiceWorker,)

    @extend_schema(
        operation_id="service_request_status_update",
        summary="Update service request status",
        description=(
            "Updates the status of a service request. Managers may update "
            "requests belonging to their building, while service workers "
            "may update only requests assigned to them."
        ),
        tags=["Service Requests"],
        request=UpdateServiceRequestStatusSerializer,
        responses={
            status.HTTP_200_OK: ServiceRequestDetailSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "Request data is invalid or the requested status "
                    "transition is not allowed."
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
                    "The authenticated user cannot update this request."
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
        input_serializer = UpdateServiceRequestStatusSerializer(
            data=request.data,
        )
        input_serializer.is_valid(raise_exception=True)

        try:
            service_request = update_service_request_status(
                service_request_id=service_request_id,
                actor=request.user,
                new_status=input_serializer.validated_data["status"],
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
                        "You are not allowed to update this "
                        "service request."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        except InvalidStatusTransitionError:
            return Response(
                data={
                    "detail": (
                        "The requested status transition is not allowed."
                    ),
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