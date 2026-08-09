from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet

from apps.reservations.models import Reservation


def list_reservations_for_user(
    *,
    user: AbstractBaseUser,
) -> QuerySet:
    return (
        Reservation.objects.filter(user=user)
        .select_related("session", "amenity", "amenity__building")
        .order_by("-created_at")
    )
