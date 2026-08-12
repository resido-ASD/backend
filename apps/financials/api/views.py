from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager
from apps.financials.api.serializers import (
    ServiceCostSerializer,
    SettlementInputSerializer,
    SettlementPreviewSerializer,
)
from apps.financials.exceptions import (
    BuildingHasNoUnitsError,
    FinancialAccessDeniedError,
    InsufficientWalletBalanceError,
    NextBillingPeriodNotFoundError,
    RequestingUnitRequiredError,
    ServiceCostAlreadySettledError,
    ServiceRequestNotCompletedError,
    ServiceRequestNotFoundError,
)
from apps.financials.services import preview_service_cost, settle_service_cost


EXPECTED_ERRORS = (
    BuildingHasNoUnitsError,
    FinancialAccessDeniedError,
    InsufficientWalletBalanceError,
    NextBillingPeriodNotFoundError,
    RequestingUnitRequiredError,
    ServiceCostAlreadySettledError,
    ServiceRequestNotCompletedError,
    ServiceRequestNotFoundError,
)


def financial_error_response(error):
    if isinstance(error, ServiceRequestNotFoundError):
        return Response(
            {"detail": "Service request not found."},
            status=status.HTTP_404_NOT_FOUND,
        )
    if isinstance(error, FinancialAccessDeniedError):
        return Response(
            {"detail": "You cannot settle requests for this building."},
            status=status.HTTP_403_FORBIDDEN,
        )
    if isinstance(error, ServiceCostAlreadySettledError):
        return Response(
            {"detail": "This service request has already been settled."},
            status=status.HTTP_409_CONFLICT,
        )

    messages = {
        BuildingHasNoUnitsError: "The building does not have any units.",
        InsufficientWalletBalanceError: (
            "The building wallet balance is insufficient."
        ),
        NextBillingPeriodNotFoundError: (
            "The building does not have a next billing period."
        ),
        RequestingUnitRequiredError: (
            "The requesting-unit method requires a service request unit."
        ),
        ServiceRequestNotCompletedError: (
            "Only completed service requests can be settled."
        ),
    }
    return Response(
        {"detail": messages[type(error)]},
        status=status.HTTP_400_BAD_REQUEST,
    )


COMMON_RESPONSES = {
    status.HTTP_400_BAD_REQUEST: OpenApiResponse(
        description="The service request cannot be settled with the supplied data."
    ),
    status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
        description="Authentication credentials are missing or invalid."
    ),
    status.HTTP_403_FORBIDDEN: OpenApiResponse(
        description="The manager does not manage the request building."
    ),
    status.HTTP_404_NOT_FOUND: OpenApiResponse(
        description="The service request does not exist."
    ),
    status.HTTP_409_CONFLICT: OpenApiResponse(
        description="The service request has already been settled."
    ),
}


class SettlementPreviewAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="financial_settlement_preview",
        summary="Preview service cost settlement",
        description=(
            "Calculates next-period unit charges or the resulting wallet balance "
            "without writing financial records."
        ),
        tags=["Financial Management"],
        request=SettlementInputSerializer,
        responses={status.HTTP_200_OK: SettlementPreviewSerializer, **COMMON_RESPONSES},
    )
    def post(self, request, service_request_id):
        input_serializer = SettlementInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        try:
            preview = preview_service_cost(
                service_request_id=service_request_id,
                manager=request.user,
                **input_serializer.validated_data,
            )
        except EXPECTED_ERRORS as error:
            return financial_error_response(error)
        return Response(SettlementPreviewSerializer(preview).data)


class SettlementAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="financial_settlement_create",
        summary="Settle a completed service request",
        description=(
            "Creates next-period unit charges or atomically debits the building wallet."
        ),
        tags=["Financial Management"],
        request=SettlementInputSerializer,
        responses={status.HTTP_201_CREATED: ServiceCostSerializer, **COMMON_RESPONSES},
    )
    def post(self, request, service_request_id):
        input_serializer = SettlementInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        try:
            service_cost = settle_service_cost(
                service_request_id=service_request_id,
                manager=request.user,
                **input_serializer.validated_data,
            )
        except EXPECTED_ERRORS as error:
            return financial_error_response(error)
        return Response(
            ServiceCostSerializer(service_cost).data,
            status=status.HTTP_201_CREATED,
        )
