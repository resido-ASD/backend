from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Count, F, IntegerField, Q, QuerySet, Value
from django.db.models.functions import Greatest
from django.utils import timezone

from apps.reservations.models import Amenity, AmenitySession, Reservation


def list_amenity_availability(
    *,
    user: AbstractBaseUser,
) -> QuerySet:
    confirmed_reservations = Q(
        reservations__status=Reservation.Status.CONFIRMED,
    )

    return (
        AmenitySession.objects.filter(
            status=AmenitySession.Status.ACTIVE,
            start_time__gt=timezone.now(),
            amenity__status=Amenity.Status.ACTIVE,
            amenity__building__units__unit_residents__resident=user,
            amenity__building__units__unit_residents__moved_out_at__isnull=True,
        )
        .select_related("amenity", "amenity__building")
        .annotate(
            confirmed_reservations=Count(
                "reservations",
                filter=confirmed_reservations,
                distinct=True,
            ),
        )
        .annotate(
            remaining_capacity=Greatest(
                F("amenity__capacity") - F("confirmed_reservations"),
                Value(0),
                output_field=IntegerField(),
            ),
        )
        .distinct()
        .order_by("start_time", "amenity__name")
    )
