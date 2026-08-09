from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction

from apps.reservations.exceptions import (
    InvalidReservationStatusTransitionError,
    ReservationNotFoundError,
)
from apps.reservations.models import Amenity, AmenitySession, Reservation


@transaction.atomic
def cancel_reservation(
    *,
    reservation_id: int,
    user: AbstractBaseUser,
) -> Reservation:
    reservation_reference = (
        Reservation.objects.filter(
            pk=reservation_id,
            user=user,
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
        .select_related("session", "amenity", "amenity__building")
        .get(pk=reservation_id, user=user)
    )

    if reservation.status == Reservation.Status.CANCELLED:
        return reservation

    if reservation.status != Reservation.Status.CONFIRMED:
        raise InvalidReservationStatusTransitionError()

    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=("status", "updated_at"))

    return reservation
