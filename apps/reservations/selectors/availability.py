from datetime import datetime

from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Count, F, IntegerField, Q, QuerySet, Value
from django.db.models.functions import Greatest

from apps.reservations.models import Amenity, Reservation


def list_amenity_availability(
    *,
    user: AbstractBaseUser,
    start_time: datetime,
    end_time: datetime,
) -> QuerySet:
    overlapping_confirmed_reservations = Q(
        reservations__status=Reservation.Status.CONFIRMED,
        reservations__start_time__lt=end_time,
        reservations__end_time__gt=start_time,
    )

    return (
        Amenity.objects.filter(
            status=Amenity.Status.ACTIVE,
            building__units__unit_residents__resident=user,
            building__units__unit_residents__moved_out_at__isnull=True,
        )
        .select_related("building")
        .annotate(
            confirmed_reservations=Count(
                "reservations",
                filter=overlapping_confirmed_reservations,
                distinct=True,
            ),
        )
        .annotate(
            remaining_capacity=Greatest(
                F("capacity") - F("confirmed_reservations"),
                Value(0),
                output_field=IntegerField(),
            ),
        )
        .distinct()
        .order_by("building__name", "name")
    )

