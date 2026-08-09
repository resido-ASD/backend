from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet

from apps.reservations.models import AmenitySession


def list_sessions_for_manager(
    *,
    manager: AbstractBaseUser,
) -> QuerySet:
    return (
        AmenitySession.objects.filter(
            amenity__building__manager=manager,
        )
        .select_related("amenity", "amenity__building")
        .order_by("start_time", "amenity__name")
    )

