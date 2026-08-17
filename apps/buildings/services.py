from django.db import IntegrityError, transaction

from apps.buildings.exceptions import (
    ActiveResidencyExistsError,
    DuplicateResidencyRequestError,
    ResidencyUnitUnavailableError,
)
from apps.buildings.models import (
    Building,
    ResidencyRequest,
    Unit,
    UnitResident,
)


@transaction.atomic
def create_pending_residency_request(*, resident, unit_id: int):
    if UnitResident.objects.filter(
        resident=resident,
        moved_out_at__isnull=True,
    ).exists():
        raise ActiveResidencyExistsError()

    if ResidencyRequest.objects.filter(
        resident=resident,
        status=ResidencyRequest.Status.PENDING,
    ).exists():
        raise DuplicateResidencyRequestError()

    unit = (
        Unit.objects.select_for_update()
        .select_related("building")
        .filter(
            pk=unit_id,
            building__status=Building.Status.ACTIVE,
        )
        .exclude(occupancy_status=Unit.OccupancyStatus.MAINTENANCE)
        .first()
    )
    if unit is None:
        raise ResidencyUnitUnavailableError()

    try:
        return ResidencyRequest.objects.create(
            resident=resident,
            unit=unit,
        )
    except IntegrityError as exc:
        raise DuplicateResidencyRequestError() from exc
