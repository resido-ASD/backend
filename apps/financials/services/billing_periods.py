from django.db import IntegrityError, transaction

from apps.buildings.models import Building
from apps.financials.exceptions import (
    BillingPeriodAlreadyExistsError,
    BillingPeriodOverlapError,
    FinancialAccessDeniedError,
    InvalidBillingPeriodDatesError,
    NextBillingPeriodNotFoundError,
)
from apps.financials.models import BillingPeriod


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

