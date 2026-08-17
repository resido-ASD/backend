from django.db.models import Prefetch
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager
from apps.buildings.api.serializers import (
    ManagerResidencyRequestSerializer,
    RegistrationBuildingOptionSerializer,
    ReviewResidencyRequestSerializer,
)
from apps.buildings.exceptions import (
    ActiveResidencyExistsError,
    InvalidResidencyRequestTransitionError,
    ResidencyRequestNotFoundError,
    ResidencyUnitUnavailableError,
)
from apps.buildings.models import Building, ResidencyRequest, Unit
from apps.buildings.selectors import list_residency_requests_for_manager
from apps.buildings.services import review_residency_request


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


class ManagerResidencyRequestCollectionAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="buildings_manager_residency_requests_list",
        summary="List managed residency requests",
        description=(
            "Returns residency requests only for buildings managed by the "
            "authenticated approved manager."
        ),
        tags=["Buildings"],
        responses={
            status.HTTP_200_OK: ManagerResidencyRequestSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only approved managers can view requests.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        residency_requests = list_residency_requests_for_manager(
            manager=request.user,
        )
        serializer = ManagerResidencyRequestSerializer(
            residency_requests,
            many=True,
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class BaseReviewResidencyRequestAPIView(APIView):
    permission_classes = (IsManager,)
    target_status = None

    def review(self, request: Request, residency_request_id: int) -> Response:
        input_serializer = ReviewResidencyRequestSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            residency_request = review_residency_request(
                manager=request.user,
                request_id=residency_request_id,
                target_status=self.target_status,
                review_note=input_serializer.validated_data["review_note"],
            )
        except ResidencyRequestNotFoundError:
            return Response(
                {"detail": "Residency request not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidResidencyRequestTransitionError:
            return Response(
                {"detail": "Only pending requests can be reviewed."},
                status=status.HTTP_409_CONFLICT,
            )
        except ActiveResidencyExistsError:
            return Response(
                {"detail": "The resident already has an active unit."},
                status=status.HTTP_409_CONFLICT,
            )
        except ResidencyUnitUnavailableError:
            return Response(
                {"detail": "The selected unit is no longer available."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = ManagerResidencyRequestSerializer(residency_request)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ApproveResidencyRequestAPIView(BaseReviewResidencyRequestAPIView):
    target_status = ResidencyRequest.Status.APPROVED

    @extend_schema(
        operation_id="buildings_manager_residency_requests_approve",
        summary="Approve residency request",
        description=(
            "Approves a pending request in a managed building, creates the "
            "resident membership, and marks the unit as occupied atomically."
        ),
        tags=["Buildings"],
        request=ReviewResidencyRequestSerializer,
        responses={
            status.HTTP_200_OK: ManagerResidencyRequestSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Request data is invalid.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only approved managers can approve requests.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The request does not exist or is inaccessible.",
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description=(
                    "The request was already reviewed, the resident already "
                    "has an active unit, or the unit is unavailable."
                ),
            ),
        },
    )
    def patch(
        self,
        request: Request,
        residency_request_id: int,
    ) -> Response:
        return self.review(request, residency_request_id)


class RejectResidencyRequestAPIView(BaseReviewResidencyRequestAPIView):
    target_status = ResidencyRequest.Status.REJECTED

    @extend_schema(
        operation_id="buildings_manager_residency_requests_reject",
        summary="Reject residency request",
        description=(
            "Rejects a pending request in a building managed by the "
            "authenticated approved manager."
        ),
        tags=["Buildings"],
        request=ReviewResidencyRequestSerializer,
        responses={
            status.HTTP_200_OK: ManagerResidencyRequestSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Request data is invalid.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only approved managers can reject requests.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The request does not exist or is inaccessible.",
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="Only pending requests can be rejected.",
            ),
        },
    )
    def patch(
        self,
        request: Request,
        residency_request_id: int,
    ) -> Response:
        return self.review(request, residency_request_id)
