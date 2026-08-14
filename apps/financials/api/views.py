from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager, IsResident, IsResidentOrManager
from apps.financials.api.serializers import (
    BuildingWalletSerializer,
    ChargePaymentSerializer,
    ChargeQuerySerializer,
    PaginatedPaymentHistorySerializer,
    PaymentHistoryQuerySerializer,
    ServiceCostSerializer,
    SettlementInputSerializer,
    SettlementPreviewSerializer,
    UnitChargeSerializer,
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
    UnitChargeAccessDeniedError,
    UnitChargeAlreadyPaidError,
    UnitChargeNotFoundError,
)
from apps.financials.selectors.charges import (
    list_resident_charges,
    list_resident_payment_history,
    list_resident_statements,
)
from apps.financials.selectors.wallet import list_wallet_balances_for_user
from apps.financials.services import (
    pay_unit_charge,
    preview_service_cost,
    settle_service_cost,
)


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


class PaymentHistoryPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


RESIDENT_RESPONSES = {
    status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
        description="Authentication credentials are missing or invalid."
    ),
    status.HTTP_403_FORBIDDEN: OpenApiResponse(
        description="Only residents can access this endpoint."
    ),
}


class ResidentChargeListAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="financial_resident_charge_list",
        summary="List resident unit charges",
        description=(
            "Returns charges for every unit in which the authenticated resident "
            "currently has an active residency."
        ),
        tags=["Resident Finance"],
        parameters=[ChargeQuerySerializer],
        responses={status.HTTP_200_OK: UnitChargeSerializer(many=True), **RESIDENT_RESPONSES},
    )
    def get(self, request):
        query = ChargeQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        charges = list_resident_charges(
            resident=request.user,
            **query.validated_data,
        )
        return Response(UnitChargeSerializer(charges, many=True).data)


class ResidentStatementListAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="financial_resident_statement_list",
        summary="List current and next resident statements",
        tags=["Resident Finance"],
        parameters=[ChargeQuerySerializer],
        responses={status.HTTP_200_OK: UnitChargeSerializer(many=True), **RESIDENT_RESPONSES},
    )
    def get(self, request):
        query = ChargeQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        validated_data = query.validated_data.copy()
        validated_data.pop("period_status", None)
        charges = list_resident_statements(
            resident=request.user,
            **validated_data,
        )
        return Response(UnitChargeSerializer(charges, many=True).data)


class ResidentPaymentHistoryAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="financial_resident_payment_history",
        summary="List resident payment history",
        tags=["Resident Finance"],
        parameters=[PaymentHistoryQuerySerializer],
        responses={status.HTTP_200_OK: PaginatedPaymentHistorySerializer, **RESIDENT_RESPONSES},
    )
    def get(self, request):
        query = PaymentHistoryQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        payments = list_resident_payment_history(
            resident=request.user,
            ordering=query.validated_data.get("ordering", "-paid_at"),
        )
        paginator = PaymentHistoryPagination()
        page = paginator.paginate_queryset(payments, request, view=self)
        serializer = ChargePaymentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ResidentChargePaymentAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="financial_resident_charge_pay",
        summary="Pay a resident unit charge using the mock gateway",
        tags=["Resident Finance"],
        request=None,
        responses={
            status.HTTP_200_OK: ChargePaymentSerializer,
            status.HTTP_401_UNAUTHORIZED: RESIDENT_RESPONSES[status.HTTP_401_UNAUTHORIZED],
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The charge does not belong to an active resident unit."
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(description="Charge not found."),
            status.HTTP_409_CONFLICT: OpenApiResponse(description="Charge is already paid."),
        },
    )
    def post(self, request, charge_id):
        try:
            payment = pay_unit_charge(charge_id=charge_id, resident=request.user)
        except UnitChargeNotFoundError:
            return Response({"detail": "Charge not found."}, status=status.HTTP_404_NOT_FOUND)
        except UnitChargeAccessDeniedError:
            return Response(
                {"detail": "You cannot pay this charge."},
                status=status.HTTP_403_FORBIDDEN,
            )
        except UnitChargeAlreadyPaidError:
            return Response(
                {"detail": "This charge has already been paid."},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(ChargePaymentSerializer(payment).data)


class BuildingWalletListAPIView(APIView):
    permission_classes = (IsResidentOrManager,)

    @extend_schema(
        operation_id="financial_building_wallet_list",
        summary="List building wallet balances",
        description=(
            "Managers see wallets for every building they manage. "
            "Residents see the wallet balance for buildings where they "
            "currently have an active residency."
        ),
        tags=["Financial Management", "Resident Finance"],
        responses={
            status.HTTP_200_OK: BuildingWalletSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are missing or invalid."
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers and residents can access this endpoint."
            ),
        },
    )
    def get(self, request):
        wallets = list_wallet_balances_for_user(user=request.user)
        return Response(BuildingWalletSerializer(wallets, many=True).data)
