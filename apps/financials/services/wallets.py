from decimal import Decimal

from django.db import transaction

from apps.buildings.models import Building
from apps.financials.exceptions import FinancialAccessDeniedError, WalletCreditAmountError
from apps.financials.models import (
    BuildingWallet,
    UserWallet,
    UserWalletTransaction,
    WalletTransaction,
)
from apps.financials.services.allocation import CENT
from apps.financials.services.billing_periods import _lock_managed_building

@transaction.atomic
def credit_building_wallet(
    *,
    building_id: int,
    manager,
    amount: Decimal,
    description: str = "",
):
    """Credit a managed building wallet and append an audit transaction."""
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise WalletCreditAmountError()
    building = _lock_managed_building(
        building_id=building_id,
        manager=manager,
    )
    wallet, _ = BuildingWallet.objects.get_or_create(building=building)
    wallet = BuildingWallet.objects.select_for_update().get(pk=wallet.pk)
    wallet.balance += normalized_amount
    wallet.save(update_fields=("balance", "updated_at"))
    transaction_record = WalletTransaction.objects.create(
        wallet=wallet,
        transaction_type=WalletTransaction.Type.CREDIT,
        amount=normalized_amount,
        balance_after=wallet.balance,
        description=description,
    )
    return transaction_record


@transaction.atomic
def credit_user_wallet(*, user, amount: Decimal, description: str = ""):
    """Top up the authenticated manager or resident's personal wallet."""
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise WalletCreditAmountError()
    wallet, _ = UserWallet.objects.get_or_create(user=user)
    wallet = UserWallet.objects.select_for_update().get(pk=wallet.pk)
    wallet.balance += normalized_amount
    wallet.save(update_fields=("balance", "updated_at"))
    return UserWalletTransaction.objects.create(
        wallet=wallet, transaction_type=UserWalletTransaction.Type.CREDIT,
        amount=normalized_amount, balance_after=wallet.balance, description=description,
    )
