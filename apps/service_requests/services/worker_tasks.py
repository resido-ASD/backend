from django.contrib.auth import get_user_model
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied

from apps.service_requests.models import ServiceRequest


def list_worker_tasks(
    *,
    worker_id: int,
    request_user,
) -> QuerySet[ServiceRequest]:
    User = get_user_model()

    worker = get_object_or_404(
        User,
        pk=worker_id,
        role=User.Role.SERVICE_WORKER,
        is_active=True,
    )

    if request_user.role == User.Role.SERVICE_WORKER:
        if request_user.pk != worker.pk:
            raise PermissionDenied(
                "You can only view your own assigned tasks."
            )
    elif (
        request_user.role != User.Role.MANAGER
        or not request_user.is_approved_manager
    ):
        raise PermissionDenied(
            "You do not have permission to view worker tasks."
        )

    return ServiceRequest.objects.filter(
        assigned_worker=worker,
    ).select_related(
        "building",
        "unit",
        "resident",
        "service_cost",
    )
