from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.buildings.models import Unit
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
from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
)
from apps.service_requests.models import ServiceRequest
from apps.financials.services.allocation import CENT, allocate_equally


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
