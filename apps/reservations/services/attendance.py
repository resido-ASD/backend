from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.reservations.exceptions import (
    AttendanceBeforeSessionEndError,
    InvalidReservationStatusTransitionError,
    ReservationNotFoundError,
)
from apps.reservations.models import Amenity, AmenitySession, Reservation


@transaction.atomic
def mark_reservation_attended(
    *,
    reservation_id: int,
    manager: AbstractBaseUser,
) -> Reservation:
    reservation_reference = (
        Reservation.objects.filter(
            pk=reservation_id,
            amenity__building__manager=manager,
        )
        .values("amenity_id", "session_id")
        .first()
    )

    if reservation_reference is None:
        raise ReservationNotFoundError()

    Amenity.objects.select_for_update().get(
        pk=reservation_reference["amenity_id"],
    )
    AmenitySession.objects.select_for_update().get(
        pk=reservation_reference["session_id"],
    )
    reservation = (
        Reservation.objects.select_for_update()
        .select_related(
            "user",
            "session",
            "amenity",
            "amenity__building",
        )
        .get(
            pk=reservation_id,
            amenity__building__manager=manager,
        )
    )

    if reservation.status == Reservation.Status.ATTENDED:
        return reservation

    if reservation.status != Reservation.Status.CONFIRMED:
        raise InvalidReservationStatusTransitionError()

    if reservation.session.end_time > timezone.now():
        raise AttendanceBeforeSessionEndError()

    reservation.status = Reservation.Status.ATTENDED
    reservation.save(update_fields=("status", "updated_at"))

    return reservation
