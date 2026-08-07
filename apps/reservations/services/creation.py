from datetime import datetime

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.buildings.models import UnitResident
from apps.reservations.exceptions import (
    AmenityNotFoundError,
    AmenityUnavailableError,
    ConflictingReservationError,
    InvalidReservationTimeError,
    ReservationAccessDeniedError,
    ReservationCapacityExceededError,
)
from apps.reservations.models import Amenity, Reservation


@transaction.atomic
def create_reservation(
    *,
    user: AbstractBaseUser,
    amenity_id: int,
    start_time: datetime,
    end_time: datetime,
) -> Reservation:
    if end_time <= start_time or start_time <= timezone.now():
        raise InvalidReservationTimeError()

    amenity = (
        Amenity.objects.select_for_update()
        .select_related("building")
        .filter(pk=amenity_id)
        .first()
    )

    if amenity is None:
        raise AmenityNotFoundError()

    if amenity.status != Amenity.Status.ACTIVE:
        raise AmenityUnavailableError()

    is_active_resident = UnitResident.objects.filter(
        resident=user,
        unit__building_id=amenity.building_id,
        moved_out_at__isnull=True,
    ).exists()

    if not is_active_resident:
        raise ReservationAccessDeniedError()

    overlapping_reservations = Reservation.objects.filter(
        amenity=amenity,
        status=Reservation.Status.CONFIRMED,
        start_time__lt=end_time,
        end_time__gt=start_time,
    )

    if overlapping_reservations.filter(user=user).exists():
        raise ConflictingReservationError()

    if overlapping_reservations.count() >= amenity.capacity:
        raise ReservationCapacityExceededError()

    return Reservation.objects.create(
        amenity=amenity,
        user=user,
        start_time=start_time,
        end_time=end_time,
        status=Reservation.Status.CONFIRMED,
    )

