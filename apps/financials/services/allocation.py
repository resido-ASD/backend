from decimal import Decimal, ROUND_DOWN

from apps.financials.exceptions import BuildingHasNoUnitsError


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
            base_amount
            + (CENT if index < remainder_in_cents else Decimal("0"))
            + Decimal("1.00"),
        )
        for index, unit_id in enumerate(ordered_unit_ids)
    ]
