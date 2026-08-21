from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.buildings.models import Building, Unit
from apps.financials.exceptions import (
    BuildingHasNoUnitsError,
    FinancialAccessDeniedError,
    NextBillingPeriodNotFoundError,
    PersonalWalletInsufficientBalanceError,
    UnitChargeAccessDeniedError,
    UnitChargeAlreadyPaidError,
    UnitChargeNotFoundError,
)
from apps.financials.models import (
    BillingPeriod,
    ChargePayment,
    PaymentMethod,
    UnitCharge,
    UserWallet,
    UserWalletTransaction,
)
from apps.financials.services.allocation import CENT


def _lock_managed_building_by_name(*, building_name: str, manager):
    building = (
        Building.objects.select_for_update()
        .filter(name=building_name, manager=manager)
        .first()
    )
    if building is None:
        raise FinancialAccessDeniedError()
    return building


@transaction.atomic
def create_monthly_charges(
    *,
    building_name: str,
    manager,
    amount: Decimal,
    title: str,
    billing_period_id=None,
    unit_ids=None,
):
    """Create one next/current-period manual charge per selected active unit."""
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise ValueError("The monthly charge amount must be greater than zero.")
    building = _lock_managed_building_by_name(
        building_name=building_name,
        manager=manager,
    )
    periods = BillingPeriod.objects.select_for_update().filter(building=building)
    period = periods.filter(pk=billing_period_id).first() if billing_period_id else periods.filter(status=BillingPeriod.Status.NEXT).first()
    if period is None:
        raise NextBillingPeriodNotFoundError()
    units = Unit.objects.filter(building=building)
    if unit_ids:
        units = units.filter(id__in=unit_ids)
    active_unit_ids = list(
        units.filter(unit_residents__moved_out_at__isnull=True)
        .values_list("id", flat=True)
        .distinct()
    )
    units = list(
        Unit.objects.select_for_update()
        .filter(id__in=active_unit_ids)
        .order_by("id")
    )
    if not units:
        raise BuildingHasNoUnitsError()
    return UnitCharge.objects.bulk_create([
        UnitCharge(unit=unit, billing_period=period, title=title.strip(), amount=normalized_amount,
                   payment_method=PaymentMethod.MONTHLY_CHARGE)
        for unit in units
    ])


@transaction.atomic
def pay_unit_charge(*, charge_id: int, resident, use_wallet=False):
    """Settle a resident-owned unit charge through the mock gateway."""
    charge = (
        UnitCharge.objects.select_for_update(of=("self",))
        .select_related("unit", "billing_period", "service_cost")
        .filter(pk=charge_id)
        .first()
    )
    if charge is None:
        raise UnitChargeNotFoundError()
    if not charge.unit.unit_residents.filter(
        resident=resident,
        moved_out_at__isnull=True,
    ).exists():
        raise UnitChargeAccessDeniedError()
    if charge.status == UnitCharge.Status.PAID:
        raise UnitChargeAlreadyPaidError()

    if use_wallet:
        wallet, _ = UserWallet.objects.get_or_create(user=resident)
        wallet = UserWallet.objects.select_for_update().get(pk=wallet.pk)
        if wallet.balance < charge.amount:
            raise PersonalWalletInsufficientBalanceError()
        wallet.balance -= charge.amount
        wallet.save(update_fields=("balance", "updated_at"))
        UserWalletTransaction.objects.create(
            wallet=wallet, transaction_type=UserWalletTransaction.Type.DEBIT,
            amount=charge.amount, balance_after=wallet.balance,
            description=f"Payment for charge #{charge.pk}",
        )

    paid_at = timezone.now()
    payment = ChargePayment.objects.create(
        charge=charge,
        paid_by=resident,
        amount=charge.amount,
        paid_at=paid_at, provider="personal_wallet" if use_wallet else "mock_gateway",
    )
    charge.status = UnitCharge.Status.PAID
    charge.paid_at = paid_at
    charge.save(update_fields=("status", "paid_at", "updated_at"))
    return payment


@transaction.atomic
def mark_unit_charge_paid_by_manager(*, charge_id: int, manager):
    charge = UnitCharge.objects.select_for_update().select_related("unit__building").filter(pk=charge_id).first()
    if charge is None:
        raise UnitChargeNotFoundError()
    if charge.unit.building.manager_id != manager.pk:
        raise FinancialAccessDeniedError()
    if charge.status == UnitCharge.Status.PAID:
        raise UnitChargeAlreadyPaidError()
    paid_at = timezone.now()
    payment = ChargePayment.objects.create(charge=charge, paid_by=manager, amount=charge.amount, provider="manager_recorded", paid_at=paid_at)
    charge.status = UnitCharge.Status.PAID
    charge.paid_at = paid_at
    charge.save(update_fields=("status", "paid_at", "updated_at"))
    return payment
