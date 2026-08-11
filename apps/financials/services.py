from decimal import Decimal, ROUND_DOWN

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.buildings.models import Unit
from apps.financials.exceptions import (
    BuildingHasNoUnitsError,
    FinancialAccessDeniedError,
    InsufficientWalletBalanceError,
    OpenBillingPeriodNotFoundError,
    RequestingUnitRequiredError,
    ServiceCostAlreadySettledError,
    ServiceRequestNotCompletedError,
    ServiceRequestNotFoundError,
)
from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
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


def _get_completed_request_for_manager(*, service_request_id, manager):
    service_request = (
        ServiceRequest.objects.select_for_update()
        .select_related("building", "unit")
        .filter(pk=service_request_id)
        .first()
    )
    if service_request is None:
        raise ServiceRequestNotFoundError()
    if service_request.building.manager_id != manager.pk:
        raise FinancialAccessDeniedError()
    if service_request.status != ServiceRequest.Status.COMPLETED:
        raise ServiceRequestNotCompletedError()
    return service_request


def _get_open_billing_period(*, building_id):
    billing_period = (
        BillingPeriod.objects.select_for_update()
        .filter(building_id=building_id, status=BillingPeriod.Status.OPEN)
        .first()
    )
    if billing_period is None:
        raise OpenBillingPeriodNotFoundError()
    return billing_period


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
    )

    if ServiceCost.objects.filter(service_request=service_request).exists():
        raise ServiceCostAlreadySettledError()

    billing_period = None
    if payment_method != PaymentMethod.BUILDING_WALLET:
        billing_period = _get_open_billing_period(
            building_id=service_request.building_id,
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
