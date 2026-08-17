from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet

from apps.buildings.models import ResidencyRequest


def list_residency_requests_for_manager(
    *,
    manager: AbstractBaseUser,
) -> QuerySet:
    return (
        ResidencyRequest.objects.filter(unit__building__manager=manager)
        .select_related(
            "resident",
            "unit__building",
            "reviewed_by",
        )
        .order_by("-created_at")
    )
