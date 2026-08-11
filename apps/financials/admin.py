from django.contrib import admin

from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
)


admin.site.register(
    (BillingPeriod, BuildingWallet, ServiceCost, UnitCharge, WalletTransaction)
)
