from django.contrib import admin

from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    ChargePayment,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
)


admin.site.register((
    BillingPeriod,
    BuildingWallet,
    ChargePayment,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
))
