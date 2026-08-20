from apps.financials.models import BillingPeriod, ChargePayment, UnitCharge


ALLOWED_ORDERING = {
    "created_at": "created_at",
    "-created_at": "-created_at",
    "amount": "amount",
    "-amount": "-amount",
    "paid_at": "paid_at",
    "-paid_at": "-paid_at",
}


def _active_resident_unit_ids(resident):
    return resident.unit_residencies.filter(
        moved_out_at__isnull=True,
    ).values_list("unit_id", flat=True)


def list_resident_charges(*, resident, period_status=None, ordering="-created_at"):
    queryset = UnitCharge.objects.filter(
        unit_id__in=_active_resident_unit_ids(resident),
    ).select_related(
        "unit",
        "billing_period",
        "service_cost",
    )
    if period_status is not None:
        queryset = queryset.filter(billing_period__status=period_status)
    return queryset.order_by(ALLOWED_ORDERING.get(ordering, "-created_at"), "-id")


def list_resident_statements(*, resident, ordering="-created_at"):
    return list_resident_charges(
        resident=resident,
        ordering=ordering,
    ).filter(
        billing_period__status__in=(
            BillingPeriod.Status.CURRENT,
            BillingPeriod.Status.NEXT,
        )
    )


def list_resident_payment_history(*, resident, ordering="-paid_at"):
    return ChargePayment.objects.filter(
        charge__unit_id__in=_active_resident_unit_ids(resident),
        paid_by=resident,
    ).select_related(
        "charge",
        "charge__unit",
        "charge__billing_period",
        "charge__service_cost",
    ).order_by(ALLOWED_ORDERING.get(ordering, "-paid_at"), "-id")


def list_manager_charges(*, manager, building_id, period_status=None, ordering="-created_at"):
    queryset = UnitCharge.objects.filter(
        unit__building_id=building_id,
        unit__building__manager=manager,
    ).select_related(
        "unit",
        "billing_period",
        "service_cost",
    )
    if period_status is not None:
        queryset = queryset.filter(billing_period__status=period_status)
    return queryset.order_by(ALLOWED_ORDERING.get(ordering, "-created_at"), "-id")
