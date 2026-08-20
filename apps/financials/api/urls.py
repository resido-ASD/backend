from django.urls import path

from apps.financials.api.views import (
    BuildingWalletCreditAPIView,
    BuildingWalletListAPIView,
    ManagerChargeListAPIView,
    ManagerChargePaymentAPIView,
    MonthlyChargeAPIView,
    PersonalWalletAPIView,
    ResidentChargeListAPIView,
    ResidentChargePaymentAPIView,
    ResidentPaymentHistoryAPIView,
    ResidentStatementListAPIView,
    SettlementAPIView,
    SettlementPreviewAPIView,
)


app_name = "financials"

urlpatterns = [
    path("wallet/", BuildingWalletListAPIView.as_view(), name="building-wallet-list"),
    path("wallet/me/", PersonalWalletAPIView.as_view(), name="personal-wallet"),
    path(
        "buildings/<int:building_id>/wallet/credit/",
        BuildingWalletCreditAPIView.as_view(),
        name="building-wallet-credit",
    ),
    path(
        "buildings/<int:building_id>/charges/",
        ManagerChargeListAPIView.as_view(),
        name="manager-charge-list",
    ),
    path(
        "buildings/<str:building_name>/monthly-charges/",
        MonthlyChargeAPIView.as_view(),
        name="monthly-charge-create",
    ),
    path("charges/", ResidentChargeListAPIView.as_view(), name="resident-charge-list"),
    path("charges/<int:charge_id>/pay/", ResidentChargePaymentAPIView.as_view(), name="resident-charge-pay"),
    path("charges/<int:charge_id>/mark-paid/", ManagerChargePaymentAPIView.as_view(), name="manager-charge-mark-paid"),
    path("statements/", ResidentStatementListAPIView.as_view(), name="resident-statement-list"),
    path("payment-history/", ResidentPaymentHistoryAPIView.as_view(), name="resident-payment-history"),
    path(
        "service-requests/<int:service_request_id>/settlement-preview/",
        SettlementPreviewAPIView.as_view(),
        name="settlement-preview",
    ),
    path(
        "service-requests/<int:service_request_id>/settle/",
        SettlementAPIView.as_view(),
        name="settlement",
    ),
]
