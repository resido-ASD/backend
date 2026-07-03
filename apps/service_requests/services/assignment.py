from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.db.models import Model
from django.utils import timezone

from apps.service_requests.exceptions import (
    InvalidServiceWorkerError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
)


@transaction.atomic
def assign_service_request(
    *,
    service_request_id: int,
    manager: AbstractBaseUser,
    worker_id: int,
) -> Model:
    User = get_user_model()

    ServiceRequest = apps.get_model(
        "service_requests",
        "ServiceRequest",
    )

    service_request = (
        ServiceRequest.objects
        .select_for_update()
        .select_related("building")
        .filter(pk=service_request_id)
        .first()
    )

    if service_request is None:
        raise ServiceRequestNotFoundError()

    if service_request.building.manager_id != manager.pk:
        raise ServiceRequestAccessDeniedError()

    worker = User._default_manager.filter(
        pk=worker_id,
        role=User.Role.SERVICE_WORKER.value,
        is_active=True,
    ).first()

    if worker is None:
        raise InvalidServiceWorkerError()

    service_request.assigned_worker = worker
    service_request.assigned_by = manager
    service_request.assigned_at = timezone.now()
    service_request.status = ServiceRequest.Status.ASSIGNED

    service_request.save(
        update_fields=[
            "assigned_worker",
            "assigned_by",
            "assigned_at",
            "status",
            "updated_at",
        ]
    )

    return service_request