from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction

from apps.buildings.models import Building, Unit
from apps.service_requests.exceptions import (
    BuildingNotFoundError,
    InvalidUnitError,
)
from apps.service_requests.models import ServiceRequest


@transaction.atomic
def create_service_request(
    *,
    resident: AbstractBaseUser,
    title: str,
    description: str,
    building_id: int,
    unit_id: int | None = None,
) -> ServiceRequest:
    building = Building.objects.filter(
        pk=building_id,
    ).first()

    if building is None:
        raise BuildingNotFoundError()

    unit = None

    if unit_id is not None:
        unit = Unit.objects.filter(
            pk=unit_id,
            building=building,
        ).first()

        if unit is None:
            raise InvalidUnitError()

    return ServiceRequest.objects.create(
        title=title,
        description=description,
        resident=resident,
        building=building,
        unit=unit,
    )