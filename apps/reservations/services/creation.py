from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.buildings.models import UnitResident
from apps.reservations.exceptions import (
    AmenitySessionNotFoundError,
    AmenitySessionUnavailableError,
    AmenityUnavailableError,
    ConflictingReservationError,
    ReservationAccessDeniedError,
    ReservationCapacityExceededError,
)
from apps.reservations.models import Amenity, AmenitySession, Reservation


@transaction.atomic
def create_reservation(
    *,
    user: AbstractBaseUser,
    session_id: int,
) -> Reservation:
    session_reference = (
        AmenitySession.objects
        .filter(pk=session_id)
        .values("amenity_id")
        .first()
    )

    if session_reference is None:
        raise AmenitySessionNotFoundError()

    amenity = (
        Amenity.objects.select_for_update()
        .select_related("building")
        .get(pk=session_reference["amenity_id"])
    )
    session = AmenitySession.objects.select_for_update().get(pk=session_id)

    if amenity.status != Amenity.Status.ACTIVE:
        raise AmenityUnavailableError()

    if (
        session.status != AmenitySession.Status.ACTIVE
        or session.start_time <= timezone.now()
    ):
        raise AmenitySessionUnavailableError()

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
        start_time__lt=session.end_time,
        end_time__gt=session.start_time,
    )

    if overlapping_reservations.filter(user=user).exists():
        raise ConflictingReservationError()

    if overlapping_reservations.count() >= amenity.capacity:
        raise ReservationCapacityExceededError()

    return Reservation.objects.create(
        amenity=amenity,
        session=session,
        user=user,
        start_time=session.start_time,
        end_time=session.end_time,
        status=Reservation.Status.CONFIRMED,
    )
