from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet


def list_service_requests_for_user(
    *,
    user: AbstractBaseUser,
) -> QuerySet:
    User = get_user_model()
    ServiceRequest = apps.get_model(
        "service_requests",
        "ServiceRequest",
    )

    queryset = ServiceRequest.objects.select_related(
        "resident",
        "assigned_worker",
        "building",
        "unit",
        "service_cost",
    ).order_by("-created_at")

    if user.role == User.Role.RESIDENT.value:
        return queryset.filter(
            resident=user,
        )

    if user.role == User.Role.MANAGER.value:
        return queryset.filter(
            building__manager=user,
        )

    return queryset.none()
