from decimal import Decimal, ROUND_DOWN

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.buildings.models import Building, Unit
from apps.financials.exceptions import (
    BillingPeriodAlreadyExistsError,
    BillingPeriodOverlapError,
    BuildingHasNoUnitsError,
    FinancialAccessDeniedError,
    InsufficientWalletBalanceError,
    InvalidBillingPeriodDatesError,
    NextBillingPeriodNotFoundError,
    RequestingUnitRequiredError,
    ServiceCostAlreadySettledError,
    ServiceRequestNotCompletedError,
    ServiceRequestNotFoundError,
    WalletCreditAmountError,
    UnitChargeAccessDeniedError,
    UnitChargeAlreadyPaidError,
    UnitChargeNotFoundError,
    PersonalWalletInsufficientBalanceError,
)
from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    ChargePayment,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
    UserWallet,
    UserWalletTransaction,
    WalletTransaction,
)
from apps.service_requests.models import ServiceRequest


CENT = Decimal("0.01")


def allocate_equally(*, amount: Decimal, unit_ids: list[int]):
    """Allocate an amount deterministically without losing a cent."""
    ordered_unit_ids = sorted(unit_ids)
    if not ordered_unit_ids:
        raise BuildingHasNoUnitsError()

    normalized_amount = Decimal(amount).quantize(CENT)
    base_amount = (normalized_amount / len(ordered_unit_ids)).quantize(
        CENT,
        rounding=ROUND_DOWN,
    )
    remainder_in_cents = int(
        (normalized_amount - base_amount * len(ordered_unit_ids)) / CENT
    )

    return [
        (
            unit_id,
            base_amount + (CENT if index < remainder_in_cents else Decimal("0")),
        )
        for index, unit_id in enumerate(ordered_unit_ids)
    ]


def _get_completed_request_for_manager(
    *, service_request_id, manager, lock=False
):
    queryset = ServiceRequest.objects.select_related("building")
    if lock:
        # Lock only the service-request row. Joining the nullable `unit`
        # relation here would create an outer join that PostgreSQL cannot
        # lock with FOR UPDATE.
        queryset = queryset.select_for_update(of=("self",))
    else:
        queryset = queryset.select_related("unit")
    service_request = queryset.filter(pk=service_request_id).first()
    if service_request is None:
        raise ServiceRequestNotFoundError()
    if service_request.building.manager_id != manager.pk:
        raise FinancialAccessDeniedError()
    if service_request.status != ServiceRequest.Status.COMPLETED:
        raise ServiceRequestNotCompletedError()
    return service_request


def _get_next_billing_period(*, building_id, lock=False):
    queryset = BillingPeriod.objects.filter(
        building_id=building_id,
        status=BillingPeriod.Status.NEXT,
    )
    if lock:
        queryset = queryset.select_for_update()
    billing_period = queryset.first()
    if billing_period is None:
        raise NextBillingPeriodNotFoundError()
    return billing_period


def preview_service_cost(
    *,
    service_request_id: int,
    manager,
    amount: Decimal,
    payment_method: str,
):
    """Calculate a settlement preview without writing financial records."""
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise ValueError("The service cost amount must be greater than zero.")
    if payment_method not in PaymentMethod.values:
        raise ValueError("Unsupported payment method.")

    service_request = _get_completed_request_for_manager(
        service_request_id=service_request_id,
        manager=manager,
    )
    if ServiceCost.objects.filter(service_request=service_request).exists():
        raise ServiceCostAlreadySettledError()

    billing_period = None
    allocations = []
    if payment_method != PaymentMethod.BUILDING_WALLET:
        billing_period = _get_next_billing_period(
            building_id=service_request.building_id
        )

    if payment_method == PaymentMethod.EQUAL_SPLIT:
        units = list(
            Unit.objects.filter(building=service_request.building)
            .order_by("id")
            .values("id", "unit_number")
        )
        amounts = dict(
            allocate_equally(
                amount=normalized_amount,
                unit_ids=[unit["id"] for unit in units],
            )
        )
        allocations = [
            {
                "unit_id": unit["id"],
                "unit_number": unit["unit_number"],
                "amount": amounts[unit["id"]],
            }
            for unit in units
        ]
    elif payment_method == PaymentMethod.REQUESTING_UNIT:
        if service_request.unit_id is None:
            raise RequestingUnitRequiredError()
        allocations = [
            {
                "unit_id": service_request.unit_id,
                "unit_number": service_request.unit.unit_number,
                "amount": normalized_amount,
            }
        ]

    wallet_balance = (
        BuildingWallet.objects.filter(building=service_request.building)
        .values_list("balance", flat=True)
        .first()
    )
    if wallet_balance is None:
        wallet_balance = Decimal("0.00")

    wallet_balance_after = wallet_balance
    can_settle = True
    if payment_method == PaymentMethod.BUILDING_WALLET:
        wallet_balance_after = wallet_balance - normalized_amount
        can_settle = wallet_balance_after >= 0

    return {
        "service_request_id": service_request.id,
        "amount": normalized_amount,
        "payment_method": payment_method,
        "billing_period_id": billing_period.id if billing_period else None,
        "billing_period_label": billing_period.label if billing_period else None,
        "allocations": allocations,
        "wallet_balance": wallet_balance,
        "wallet_balance_after": wallet_balance_after,
        "can_settle": can_settle,
    }


def _lock_managed_building(*, building_id, manager):
    building = (
        Building.objects.select_for_update().filter(pk=building_id).first()
    )
    if building is None or building.manager_id != manager.pk:
        raise FinancialAccessDeniedError()
    return building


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
def create_billing_period(
    *,
    building_id: int,
    manager,
    label: str,
    starts_on,
    ends_on,
    status: str,
):
    """Create a non-overlapping current or next billing period."""
    building = _lock_managed_building(
        building_id=building_id,
        manager=manager,
    )
    if status not in {BillingPeriod.Status.CURRENT, BillingPeriod.Status.NEXT}:
        raise ValueError("A new billing period must be current or next.")
    if ends_on < starts_on:
        raise InvalidBillingPeriodDatesError()
    if BillingPeriod.objects.filter(
        building=building,
        starts_on__lte=ends_on,
        ends_on__gte=starts_on,
    ).exists():
        raise BillingPeriodOverlapError()
    if BillingPeriod.objects.filter(building=building, status=status).exists():
        raise BillingPeriodAlreadyExistsError()

    try:
        return BillingPeriod.objects.create(
            building=building,
            label=label,
            starts_on=starts_on,
            ends_on=ends_on,
            status=status,
        )
    except IntegrityError as error:
        raise BillingPeriodAlreadyExistsError() from error


@transaction.atomic
def promote_next_billing_period(*, building_id: int, manager):
    """Close the current period and atomically promote the next one."""
    building = _lock_managed_building(
        building_id=building_id,
        manager=manager,
    )
    periods = BillingPeriod.objects.select_for_update().filter(building=building)
    next_period = periods.filter(status=BillingPeriod.Status.NEXT).first()
    if next_period is None:
        raise NextBillingPeriodNotFoundError()

    current_period = periods.filter(status=BillingPeriod.Status.CURRENT).first()
    if current_period is not None:
        current_period.status = BillingPeriod.Status.CLOSED
        current_period.save(update_fields=("status",))

    next_period.status = BillingPeriod.Status.CURRENT
    next_period.save(update_fields=("status",))
    return next_period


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


@transaction.atomic
def settle_service_cost(
    *,
    service_request_id: int,
    manager,
    amount: Decimal,
    payment_method: str,
):
    """Settle one completed request and return its immutable cost record."""
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise ValueError("The service cost amount must be greater than zero.")
    if payment_method not in PaymentMethod.values:
        raise ValueError("Unsupported payment method.")

    service_request = _get_completed_request_for_manager(
        service_request_id=service_request_id,
        manager=manager,
        lock=True,
    )

    if ServiceCost.objects.filter(service_request=service_request).exists():
        raise ServiceCostAlreadySettledError()

    billing_period = None
    if payment_method != PaymentMethod.BUILDING_WALLET:
        billing_period = _get_next_billing_period(
            building_id=service_request.building_id,
            lock=True,
        )

    try:
        service_cost = ServiceCost.objects.create(
            service_request=service_request,
            amount=normalized_amount,
            payment_method=payment_method,
            billing_period=billing_period,
            settled_by=manager,
            settled_at=timezone.now(),
        )
    except IntegrityError as error:
        raise ServiceCostAlreadySettledError() from error

    if payment_method == PaymentMethod.EQUAL_SPLIT:
        units = list(
            Unit.objects.filter(building=service_request.building).order_by("id")
        )
        allocations = allocate_equally(
            amount=normalized_amount,
            unit_ids=[unit.id for unit in units],
        )
        UnitCharge.objects.bulk_create(
            [
                UnitCharge(
                    unit_id=unit_id,
                    service_cost=service_cost,
                    billing_period=billing_period,
                    title=service_request.title,
                    amount=allocated_amount,
                    payment_method=payment_method,
                )
                for unit_id, allocated_amount in allocations
            ]
        )

    elif payment_method == PaymentMethod.REQUESTING_UNIT:
        if service_request.unit_id is None:
            raise RequestingUnitRequiredError()
        UnitCharge.objects.create(
            unit=service_request.unit,
            service_cost=service_cost,
            billing_period=billing_period,
            title=service_request.title,
            amount=normalized_amount,
            payment_method=payment_method,
        )

    else:
        wallet, _ = BuildingWallet.objects.get_or_create(
            building=service_request.building
        )
        wallet = BuildingWallet.objects.select_for_update().get(pk=wallet.pk)
        if wallet.balance < normalized_amount:
            raise InsufficientWalletBalanceError()

        wallet.balance -= normalized_amount
        wallet.save(update_fields=("balance", "updated_at"))
        WalletTransaction.objects.create(
            wallet=wallet,
            service_cost=service_cost,
            transaction_type=WalletTransaction.Type.DEBIT,
            amount=normalized_amount,
            balance_after=wallet.balance,
            description=(
                f"Settlement of service request #{service_request.pk}: "
                f"{service_request.title}"
            ),
        )

    return service_cost
