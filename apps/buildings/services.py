from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.buildings.exceptions import (
    ActiveResidencyExistsError,
    DuplicateResidencyRequestError,
    InvalidResidencyRequestTransitionError,
    ResidencyRequestNotFoundError,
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


def _get_locked_request_for_manager(*, manager, request_id: int):
    residency_request = (
        ResidencyRequest.objects.select_for_update(of=("self",))
        .select_related("resident", "unit__building", "reviewed_by")
        .filter(
            pk=request_id,
            unit__building__manager=manager,
        )
        .first()
    )
    if residency_request is None:
        raise ResidencyRequestNotFoundError()

    return residency_request


@transaction.atomic
def review_residency_request(
    *,
    manager,
    request_id: int,
    target_status: str,
    review_note: str = "",
):
    residency_request = _get_locked_request_for_manager(
        manager=manager,
        request_id=request_id,
    )

    if residency_request.status != ResidencyRequest.Status.PENDING:
        raise InvalidResidencyRequestTransitionError()

    if target_status not in {
        ResidencyRequest.Status.APPROVED,
        ResidencyRequest.Status.REJECTED,
    }:
        raise InvalidResidencyRequestTransitionError()

    if target_status == ResidencyRequest.Status.APPROVED:
        _activate_residency(residency_request=residency_request)

    residency_request.status = target_status
    residency_request.reviewed_by = manager
    residency_request.reviewed_at = timezone.now()
    residency_request.review_note = review_note
    residency_request.save(
        update_fields=(
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "updated_at",
        )
    )

    return residency_request


def _activate_residency(*, residency_request):
    resident_model = type(residency_request.resident)
    resident_model.objects.select_for_update().get(
        pk=residency_request.resident_id,
    )
    unit = (
        Unit.objects.select_for_update()
        .select_related("building")
        .get(pk=residency_request.unit_id)
    )

    if (
        unit.building.status != Building.Status.ACTIVE
        or unit.occupancy_status == Unit.OccupancyStatus.MAINTENANCE
    ):
        raise ResidencyUnitUnavailableError()

    if UnitResident.objects.filter(
        resident_id=residency_request.resident_id,
        moved_out_at__isnull=True,
    ).exists():
        raise ActiveResidencyExistsError()

    unit_resident, created = UnitResident.objects.get_or_create(
        unit=unit,
        resident_id=residency_request.resident_id,
        defaults={"moved_in_at": timezone.localdate()},
    )
    if not created:
        unit_resident.moved_in_at = timezone.localdate()
        unit_resident.moved_out_at = None
        unit_resident.save(
            update_fields=("moved_in_at", "moved_out_at", "updated_at")
        )

    if unit.occupancy_status != Unit.OccupancyStatus.OCCUPIED:
        unit.occupancy_status = Unit.OccupancyStatus.OCCUPIED
        unit.save(update_fields=("occupancy_status", "updated_at"))
