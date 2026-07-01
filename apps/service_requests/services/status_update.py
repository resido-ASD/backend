from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.db.models import Model
from django.utils import timezone

from apps.service_requests.exceptions import (
    InvalidStatusTransitionError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
)


@transaction.atomic
def update_service_request_status(
    *,
    service_request_id: int,
    actor: AbstractBaseUser,
    new_status: str,
) -> Model:
    User = get_user_model()

    ServiceRequest = apps.get_model(
        "service_requests",
        "ServiceRequest",
    )

    service_request = (
        ServiceRequest.objects
        .select_for_update()
        .select_related(
            "building",
            "assigned_worker",
        )
        .filter(pk=service_request_id)
        .first()
    )

    if service_request is None:
        raise ServiceRequestNotFoundError()

    manager_transitions = {
        ServiceRequest.Status.PENDING: frozenset({
            ServiceRequest.Status.CANCELLED,
        }),
        ServiceRequest.Status.ASSIGNED: frozenset({
            ServiceRequest.Status.IN_PROGRESS,
            ServiceRequest.Status.CANCELLED,
        }),
        ServiceRequest.Status.IN_PROGRESS: frozenset({
            ServiceRequest.Status.COMPLETED,
            ServiceRequest.Status.CANCELLED,
        }),
    }

    worker_transitions = {
        ServiceRequest.Status.ASSIGNED: frozenset({
            ServiceRequest.Status.IN_PROGRESS,
        }),
        ServiceRequest.Status.IN_PROGRESS: frozenset({
            ServiceRequest.Status.COMPLETED,
        }),
    }

    if actor.role == User.Role.MANAGER.value:
        if service_request.building.manager_id != actor.pk:
            raise ServiceRequestAccessDeniedError()

        allowed_transitions = manager_transitions

    elif actor.role == User.Role.SERVICE_WORKER.value:
        if service_request.assigned_worker_id != actor.pk:
            raise ServiceRequestAccessDeniedError()

        allowed_transitions = worker_transitions

    else:
        raise ServiceRequestAccessDeniedError()

    allowed_statuses = allowed_transitions.get(
        service_request.status,
        frozenset(),
    )

    if new_status not in allowed_statuses:
        raise InvalidStatusTransitionError()

    service_request.status = new_status

    update_fields = [
        "status",
        "updated_at",
    ]

    if new_status == ServiceRequest.Status.COMPLETED:
        service_request.completed_at = timezone.now()
        update_fields.append("completed_at")

    service_request.save(update_fields=update_fields)

    return service_request