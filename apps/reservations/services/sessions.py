from datetime import datetime

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.reservations.exceptions import (
    AmenityNotFoundError,
    AmenitySessionConflictError,
    AmenitySessionHasReservationsError,
    AmenitySessionNotFoundError,
    AmenityUnavailableError,
    InvalidReservationTimeError,
    ReservationAccessDeniedError,
)
from apps.reservations.models import Amenity, AmenitySession, Reservation


def _has_blocking_overlap(
    *,
    amenity: Amenity,
    start_time: datetime,
    end_time: datetime,
    exclude_session_id: int | None = None,
) -> bool:
    sessions = (
        AmenitySession.objects.filter(
            amenity=amenity,
            start_time__lt=end_time,
            end_time__gt=start_time,
        )
        .filter(
            Q(status=AmenitySession.Status.ACTIVE)
            | Q(
                reservations__status__in=(
                    Reservation.Status.CONFIRMED,
                    Reservation.Status.ATTENDED,
                ),
            ),
        )
        .distinct()
    )

    if exclude_session_id is not None:
        sessions = sessions.exclude(pk=exclude_session_id)

    return sessions.exists()


@transaction.atomic
def create_amenity_session(
    *,
    manager: AbstractBaseUser,
    amenity_id: int,
    start_time: datetime,
    end_time: datetime,
    status: str,
) -> AmenitySession:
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

    if amenity.building.manager_id != manager.pk:
        raise ReservationAccessDeniedError()

    if amenity.status != Amenity.Status.ACTIVE:
        raise AmenityUnavailableError()

    if (
        status == AmenitySession.Status.ACTIVE
        and _has_blocking_overlap(
            amenity=amenity,
            start_time=start_time,
            end_time=end_time,
        )
    ):
        raise AmenitySessionConflictError()

    return AmenitySession.objects.create(
        amenity=amenity,
        start_time=start_time,
        end_time=end_time,
        status=status,
    )


@transaction.atomic
def update_amenity_session(
    *,
    manager: AbstractBaseUser,
    session_id: int,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    status: str | None = None,
) -> AmenitySession:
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

    if amenity.building.manager_id != manager.pk:
        raise ReservationAccessDeniedError()

    new_start_time = start_time or session.start_time
    new_end_time = end_time or session.end_time
    new_status = status or session.status
    times_changed = (
        new_start_time != session.start_time
        or new_end_time != session.end_time
    )

    if new_end_time <= new_start_time:
        raise InvalidReservationTimeError()

    if new_status == AmenitySession.Status.ACTIVE:
        if new_start_time <= timezone.now():
            raise InvalidReservationTimeError()

        if _has_blocking_overlap(
            amenity=amenity,
            start_time=new_start_time,
            end_time=new_end_time,
            exclude_session_id=session.id,
        ):
            raise AmenitySessionConflictError()

    if (
        times_changed
        and Reservation.objects.filter(
            session=session,
            status__in=(
                Reservation.Status.CONFIRMED,
                Reservation.Status.ATTENDED,
            ),
        ).exists()
    ):
        raise AmenitySessionHasReservationsError()

    session.start_time = new_start_time
    session.end_time = new_end_time
    session.status = new_status
    session.save(
        update_fields=("start_time", "end_time", "status", "updated_at"),
    )

    return session
