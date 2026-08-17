from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction

from apps.buildings.services import create_pending_residency_request


@transaction.atomic
def register_user(
    *,
    first_name: str,
    last_name: str,
    email: str,
    username: str,
    role: str,
    password: str,
    unit_id: int | None = None,
) -> AbstractBaseUser:
    User = get_user_model()

    manager_approval_status = None
    if role == User.Role.MANAGER:
        manager_approval_status = User.ManagerApprovalStatus.PENDING

    user = User.objects.create_user(
        first_name=first_name,
        last_name=last_name,
        email=email,
        username=username,
        role=role,
        manager_approval_status=manager_approval_status,
        password=password,
    )

    if role == User.Role.RESIDENT:
        create_pending_residency_request(
            resident=user,
            unit_id=unit_id,
        )

    return user
