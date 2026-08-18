from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet


def get_current_user(*, user: AbstractBaseUser) -> AbstractBaseUser:
    from apps.buildings.models import Building, UnitResident

    user.current_active_residency = None
    user.current_managed_buildings = []

    if user.role == user.Role.RESIDENT:
        user.current_active_residency = (
            UnitResident.objects.filter(
                resident=user,
                moved_out_at__isnull=True,
            )
            .select_related("unit__building__manager")
            .order_by("-is_primary", "-created_at")
            .first()
        )
    elif user.role == user.Role.MANAGER:
        user.current_managed_buildings = list(
            Building.objects.filter(manager=user).order_by("name")
        )

    return user


def list_service_workers() -> QuerySet:
    User = get_user_model()

    return User.objects.filter(
        role=User.Role.SERVICE_WORKER,
        is_active=True,
    ).order_by("first_name", "last_name", "username")
